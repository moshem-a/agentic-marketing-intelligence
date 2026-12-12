import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

/**
 * Hardened Server-Side BFF Proxy (INV-2.4):
 * - Enforces strict backend API path allowlist and prevents path traversal / SSRF.
 * - Forwards ONLY allowlisted headers (Cookie, X-CSRF-Token, Content-Type, Accept, X-Request-Id).
 * - On Cloud Run, attaches a GCP Identity Token via X-Serverless-Authorization so
 *   marketing-intel-web-sa invokes private IAM-gated marketing-intel-api cleanly.
 * - Preserves all Set-Cookie headers via getSetCookie().
 */

const ALLOWED_PREFIXES = [
  "auth/csrf",
  "auth/login",
  "auth/logout",
  "auth/me",
  "dashboard/summary",
  "dashboard/trends",
  "dashboard/breakdowns",
  "campaigns",
  "chat",
  "insights",
  "workflows/run/",
  "recommendations",
  "research",
  "experiments",
  "predictive/summary",
  "synthetic/status",
  "synthetic/generate",
  "synthetic/reset",
  "system/health",
  "evaluation/latest",
];

const SAFE_SEGMENT = /^[A-Za-z0-9_\-]+$/;

function getBackendBaseUrl(): URL {
  const raw =
    process.env.BACKEND_INTERNAL_URL ||
    process.env.BACKEND_API_URL ||
    "http://127.0.0.1:8080";
  return new URL(raw);
}

function isAllowedApiPath(segments: string[]): boolean {
  if (segments.length === 0 || segments.length > 5) return false;
  for (const seg of segments) {
    if (!SAFE_SEGMENT.test(seg) || seg === "." || seg === "..") {
      return false;
    }
  }
  const joined = segments.join("/");
  return ALLOWED_PREFIXES.some(
    (prefix) => joined === prefix || joined.startsWith(prefix + "/") || (prefix.endsWith("/") && joined.startsWith(prefix))
  );
}

let cachedIdToken: { token: string; exp: number } | null = null;

async function getCloudRunIdentityToken(audience: string): Promise<string | null> {
  if (!process.env.K_SERVICE) return null;
  const now = Date.now();
  if (cachedIdToken && cachedIdToken.exp > now + 60_000) {
    return cachedIdToken.token;
  }
  try {
    const metaUrl = `http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity?audience=${encodeURIComponent(audience)}`;
    const res = await fetch(metaUrl, {
      headers: { "Metadata-Flavor": "Google" },
      cache: "no-store",
    });
    if (!res.ok) return null;
    const tok = (await res.text()).trim();
    if (tok) {
      cachedIdToken = { token: tok, exp: now + 45 * 60_000 };
      return tok;
    }
  } catch {
    return null;
  }
  return null;
}

async function proxyRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<Response> {
  const { path: segments } = await context.params;
  if (!isAllowedApiPath(segments)) {
    return NextResponse.json({ detail: "Forbidden BFF route." }, { status: 403 });
  }

  const backendBase = getBackendBaseUrl();
  const targetUrl = new URL(`/api/${segments.join("/")}`, backendBase);
  if (targetUrl.origin !== backendBase.origin) {
    return NextResponse.json({ detail: "Invalid backend origin." }, { status: 403 });
  }

  // Copy safe query string parameters
  request.nextUrl.searchParams.forEach((v, k) => {
    targetUrl.searchParams.append(k, v);
  });

  // Strict header allowlist (strip Host, Authorization, X-Forwarded-*)
  const fwdHeaders = new Headers();
  for (const h of ["cookie", "x-csrf-token", "content-type", "accept", "x-request-id"]) {
    const val = request.headers.get(h);
    if (val) fwdHeaders.set(h, val);
  }
  if (request.nextUrl.protocol === "https:" || process.env.K_SERVICE) {
    fwdHeaders.set("x-forwarded-proto", "https");
  }

  const idToken = await getCloudRunIdentityToken(backendBase.origin);
  if (idToken) {
    fwdHeaders.set("X-Serverless-Authorization", `Bearer ${idToken}`);
  }

  let body: Uint8Array | undefined;
  if (request.method === "POST" || request.method === "PATCH") {
    const MAX_BYTES = 1_048_576;
    const contentLen = Number(request.headers.get("content-length") || "0");
    if (Number.isFinite(contentLen) && contentLen > MAX_BYTES) {
      return NextResponse.json({ detail: "Payload too large (max 1 MB)." }, { status: 413 });
    }
    if (request.body) {
      const reader = request.body.getReader();
      const chunks: Uint8Array[] = [];
      let total = 0;
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        if (value) {
          total += value.byteLength;
          if (total > MAX_BYTES) {
            await reader.cancel();
            return NextResponse.json({ detail: "Payload too large (max 1 MB)." }, { status: 413 });
          }
          chunks.push(value);
        }
      }
      const merged = new Uint8Array(total);
      let offset = 0;
      for (const c of chunks) {
        merged.set(c, offset);
        offset += c.byteLength;
      }
      body = merged;
    }
  }

  try {
    const upstream = await fetch(targetUrl.toString(), {
      method: request.method,
      headers: fwdHeaders,
      body: body && body.byteLength > 0 ? Buffer.from(body) : undefined,
      cache: "no-store",
      redirect: "manual",
      signal: request.signal,
    });

    const respContentType = upstream.headers.get("content-type") || "application/json";
    const setCookies =
      typeof upstream.headers.getSetCookie === "function"
        ? upstream.headers.getSetCookie()
        : [];

    // Pass-through Server-Sent Events (SSE) streams immediately without buffering
    if (respContentType.includes("text/event-stream") && upstream.body) {
      const sseHeaders = new Headers({
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "no-cache, no-store, no-transform",
        "X-Accel-Buffering": "no",
        "X-Content-Type-Options": "nosniff",
      });
      for (const sc of setCookies) {
        sseHeaders.append("Set-Cookie", sc);
      }
      return new Response(upstream.body, {
        status: upstream.status,
        headers: sseHeaders,
      });
    }

    const respBody = await upstream.arrayBuffer();
    const out = new NextResponse(respBody, {
      status: upstream.status,
      headers: {
        "Content-Type": respContentType,
        "Cache-Control": "no-store, private",
        "X-Content-Type-Options": "nosniff",
      },
    });

    for (const sc of setCookies) {
      out.headers.append("Set-Cookie", sc);
    }
    return out;
  } catch {
    return NextResponse.json(
      { detail: "Analytics backend temporarily unreachable." },
      { status: 502 }
    );
  }
}

export async function GET(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> }
) {
  return proxyRequest(req, ctx);
}

export async function POST(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> }
) {
  return proxyRequest(req, ctx);
}

export async function PATCH(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> }
) {
  return proxyRequest(req, ctx);
}

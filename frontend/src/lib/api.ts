"use client";

/**
 * Browser API client talking exclusively to our server-side Next.js BFF (`/api/bff/...`).
 * - Zero tokens stored in localStorage/sessionStorage (uses HttpOnly session cookies).
 * - Automatically attaches Double-Submit CSRF header `X-CSRF-Token` on mutations.
 */

export type UserRole = "viewer" | "analyst" | "admin";

export interface AuthUser {
  email: string;
  display_name: string;
  role: UserRole;
}

let inMemoryCsrf = "";

export function setCsrfToken(token: string) {
  inMemoryCsrf = token || "";
}

function readCsrfFromCookie(): string {
  if (typeof document === "undefined") return inMemoryCsrf;
  const parts = document.cookie.split(";").map((c) => c.trim());
  for (const name of ["__Host-mi_csrf=", "mi_csrf="]) {
    const found = parts.find((p) => p.startsWith(name));
    if (found) {
      return decodeURIComponent(found.slice(name.length));
    }
  }
  return inMemoryCsrf;
}

export async function ensureCsrfToken(forceRefresh = false): Promise<string> {
  if (!forceRefresh) {
    const existing = readCsrfFromCookie();
    if (existing) return existing;
  }
  const res = await fetch("/api/bff/auth/csrf", {
    method: "GET",
    credentials: "include",
    cache: "no-store",
  });
  if (res.ok) {
    const data = (await res.json()) as { csrf_token?: string };
    if (data.csrf_token) {
      setCsrfToken(data.csrf_token);
      return data.csrf_token;
    }
  }
  return "";
}

export async function bffFetch<T = unknown>(
  path: string,
  options: {
    method?: "GET" | "POST" | "PATCH";
    body?: unknown;
    csrfToken?: string;
  } = {}
): Promise<T> {
  const method = options.method || "GET";
  const headers: Record<string, string> = {
    Accept: "application/json",
  };
  if (method !== "GET") {
    headers["Content-Type"] = "application/json";
    const csrf = options.csrfToken || (await ensureCsrfToken());
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
  }
  const cleanPath = path.startsWith("/") ? path.slice(1) : path;
  const res = await fetch(`/api/bff/${cleanPath}`, {
    method,
    credentials: "include",
    cache: "no-store",
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });

  const text = await res.text();
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    parsed = { detail: text || "Unexpected server response" };
  }
  if (!res.ok) {
    const msg =
      parsed && typeof parsed === "object" && "detail" in parsed
        ? String((parsed as { detail: unknown }).detail)
        : `Request failed (HTTP ${res.status})`;
    throw new Error(msg);
  }
  return parsed as T;
}

/**
 * Stream Server-Sent Events (SSE) from our Next.js BFF (`/api/bff/...`) with CSRF + HttpOnly auth.
 * Dispatches each parsed JSON event frame progressively as chunks arrive.
 */
export async function bffStreamSse<TEvent = Record<string, unknown>>(
  path: string,
  options: {
    body: unknown;
    signal?: AbortSignal;
    onEvent: (event: TEvent) => void;
  }
): Promise<void> {
  const headers: Record<string, string> = {
    Accept: "text/event-stream",
    "Content-Type": "application/json",
  };
  const csrf = await ensureCsrfToken();
  if (csrf) {
    headers["X-CSRF-Token"] = csrf;
  }
  const cleanPath = path.startsWith("/") ? path.slice(1) : path;
  const res = await fetch(`/api/bff/${cleanPath}`, {
    method: "POST",
    credentials: "include",
    cache: "no-store",
    headers,
    body: JSON.stringify(options.body),
    signal: options.signal,
  });

  if (!res.ok) {
    const errText = await res.text();
    let msg = `Request failed (HTTP ${res.status})`;
    try {
      const parsed = JSON.parse(errText) as { detail?: unknown };
      if (parsed && parsed.detail) msg = String(parsed.detail);
    } catch {
      if (errText) msg = errText;
    }
    throw new Error(msg);
  }

  if (!res.body) {
    throw new Error("Streaming body unavailable.");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const flushBlock = (block: string) => {
    const lines = block.split("\n");
    const dataLines: string[] = [];
    for (const rawLine of lines) {
      const line = rawLine.trimEnd();
      if (!line || line.startsWith(":")) continue;
      if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trimStart());
      }
    }
    if (dataLines.length === 0) return;
    const rawJson = dataLines.join("\n");
    try {
      const parsed = JSON.parse(rawJson) as TEvent;
      options.onEvent(parsed);
    } catch {
      // Ignore malformed/partial keepalive frames
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    let sepIdx = buffer.indexOf("\n\n");
    while (sepIdx !== -1) {
      const block = buffer.slice(0, sepIdx);
      buffer = buffer.slice(sepIdx + 2);
      flushBlock(block);
      sepIdx = buffer.indexOf("\n\n");
    }
  }
  const tail = decoder.decode().trim();
  if (tail) buffer += tail;
  if (buffer.trim()) {
    flushBlock(buffer);
  }
}

/** INV-1.5: Strict https:// check before rendering any external citation link. */
export function isSafeHttpsUrl(raw: string): boolean {
  try {
    const u = new URL(raw);
    return u.protocol === "https:";
  } catch {
    return false;
  }
}

export function fmtCurrency(val: number | undefined | null): string {
  const n = Number(val || 0);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: Math.abs(n) >= 100 ? 0 : 2,
  }).format(n);
}

export function fmtNumber(val: number | undefined | null): string {
  return new Intl.NumberFormat("en-US").format(Math.round(Number(val || 0)));
}

export function fmtPct(val: number | undefined | null, decimals = 1): string {
  return `${(Number(val || 0) * 100).toFixed(decimals)}%`;
}

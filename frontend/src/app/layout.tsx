import type { Metadata } from "next";
import { headers } from "next/headers";
import "./globals.css";

// Force dynamic SSR so Next.js injects the per-request cryptographic CSP nonce on every <script> tag (M-4).
export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Agentic Marketing Intelligence Platform",
  description:
    "Proactive Multi-Agent AI Marketing Intelligence Platform powered by Google ADK 2, Vertex AI Gemini 4 Hydrogen, and BigQuery.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const hdrs = await headers();
  const nonce = hdrs.get("x-nonce") || undefined;

  return (
    <html lang="en" data-csp-nonce={nonce ? "active" : "none"}>
      <head>
        <meta name="color-scheme" content="light dark" />
      </head>
      <body className="antialiased min-h-screen">{children}</body>
    </html>
  );
}

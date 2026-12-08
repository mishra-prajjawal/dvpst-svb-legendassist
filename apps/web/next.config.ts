import type { NextConfig } from "next";

const staticDocuments = ["example", "privacy"];

const config: NextConfig = {
  output: "standalone",
  agentRules: false,
  experimental: { agentUpgrade: false },
  poweredByHeader: false,
  async rewrites() {
    return staticDocuments.map((name) => ({ source: `/${name}`, destination: `/${name}.html` }));
  },
  async headers() {
    return [{
      source: "/:path*",
      headers: [{
        key: "Permissions-Policy",
        value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
      }],
    }, ...staticDocuments.flatMap((name) => [`/${name}`, `/${name}.html`]).map((source) => ({
      source,
      headers: [
        { key: "Content-Security-Policy", value: "default-src 'none'; script-src 'none'; object-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'" },
        { key: "Referrer-Policy", value: "no-referrer" },
        { key: "X-Content-Type-Options", value: "nosniff" },
      ],
    }))];
  },
};

export default config;

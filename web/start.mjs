// Use Render's public origin and Codespaces' rewritten local Origin for CSRF.
const { RENDER_EXTERNAL_HOSTNAME, PORT = "8188" } = process.env;
process.env.PORT = PORT;
// Render's proxy must be able to reach the server even if HOST was set locally.
if (RENDER_EXTERNAL_HOSTNAME) process.env.HOST = "0.0.0.0";
process.env.ORIGIN ||= RENDER_EXTERNAL_HOSTNAME
  ? "https://" + RENDER_EXTERNAL_HOSTNAME
  : "http://localhost:" + PORT;
process.env.BODY_SIZE_LIMIT ||= "6M";
await import("./build/index.js");

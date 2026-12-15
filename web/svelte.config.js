import adapter from "@sveltejs/adapter-node";
// Both Vite passes need the same hydration identifier.
process.env.FOODCONNECT_BUILD_ID ||= Date.now().toString();
const { CODESPACE_NAME, GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN, PORT = "8188" } = process.env;
const trustedOrigins = [];
if (CODESPACE_NAME && GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN) {
  trustedOrigins.push(
    `https://${CODESPACE_NAME}-${PORT}.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}`,
    `http://127.0.0.1:${PORT}`
  );
}
export default {
  kit: {
    csrf: { trustedOrigins },
    adapter: adapter(),
    version: { name: process.env.FOODCONNECT_BUILD_ID },
  },
};

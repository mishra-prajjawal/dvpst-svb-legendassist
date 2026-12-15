import assert from "node:assert/strict";
const base = process.env.TEST_URL || "http://localhost:8188";
const response = await fetch(base + "/api/v1/state", { headers: { cookie: "fc_demo=true" } });
const { csrf } = await response.json();
const cookie =
  "fc_demo=true; " +
  response.headers
    .getSetCookie()
    .map((v) => v.split(";")[0])
    .join("; ");
async function login(site, token) {
  const result = await fetch(base + "/api/v1/login", {
    method: "POST",
    headers: {
      cookie,
      "content-type": "application/json",
      "x-csrftoken": token,
      origin: site === "cross-site" ? "https://foreign.invalid" : base,
      "sec-fetch-site": site,
    },
    body: JSON.stringify({ username: "ngo1", password: "FoodDemo!2026" }),
  });
  return result.status;
}
assert.equal(await login("same-origin", csrf), 200);
assert.equal(await login("cross-site", csrf), 403);
assert.equal(await login("same-origin", "invalid"), 403);
console.log("Login 200, foreign site 403, invalid CSRF token 403");

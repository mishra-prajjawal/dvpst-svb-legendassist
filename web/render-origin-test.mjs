// Run against a private container. Send requests to loopback as a TLS-terminating
// proxy would, with Render's external hostname configured and no ORIGIN override.
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";
import { setTimeout as sleep } from "node:timers/promises";

const docker = (...args) => execFileSync("docker", args, { encoding: "utf8" }).trim();
const host = "foodconnect-preview.example.test";
for (const demoOnly of [false, true]) {
  const id = docker(
    "run",
    "--detach",
    "--cpus=0.10",
    "--memory=512000000",
    "--memory-swap=512000000",
    "--publish",
    "127.0.0.1::10000",
    "--env",
    "PORT=10000",
    "--env",
    "HOST=127.0.0.1",
    "--env",
    "DEMO_ONLY=" + demoOnly,
    "--env",
    "ENABLE_AI=false",
    "--env",
    "RENDER_EXTERNAL_HOSTNAME=" + host,
    "foodconnect:ui-check"
  );
  try {
    await exercise(id, demoOnly);
  } finally {
    docker("rm", "--force", id);
  }
}

async function exercise(id, demoOnly) {
  let base;
  const jar = new Map();
  async function call(path, body, origin = "https://" + host) {
    const r = await fetch(base + path, {
      headers: {
        cookie: Array.from(jar, ([k, v]) => k + "=" + v).join("; "),
        "x-csrftoken": jar.get(demoOnly ? "demo_sid_csrf" : "sid_csrf") || "",
        origin,
        accept: "application/json",
      },
      method: body ? "POST" : "GET",
      body: body ? new URLSearchParams(body) : undefined,
      signal: AbortSignal.timeout(8000),
    });
    for (const cookie of r.headers.getSetCookie()) {
      assert.match(cookie, /; Secure/i);
      assert.match(cookie, /; HttpOnly/i);
      const [name, value] = cookie.split(";")[0].split("=");
      jar.set(name, value);
    }
    return r;
  }
  async function ready() {
    // Docker may assign a different host port when restarting the container.
    base = "http://" + docker("port", id, "10000/tcp");
    for (let i = 0; i < 60; i++) {
      const health = await fetch(base + "/health/", { signal: AbortSignal.timeout(2000) }).catch(
        () => null
      );
      if (health) {
        assert.equal(health.status, 200, "GET /health/ failed with DEMO_ONLY=" + demoOnly);
        assert.equal(await health.text(), "ok");
        return;
      }
      await sleep(500);
    }
    throw Error("Health check failed");
  }
  await ready();
  const state = async () => (await call("/api/v1/state")).json();
  const initial = await state();
  if (!demoOnly) {
    assert.equal(initial.sim, false);
    assert.notEqual(docker("exec", id, "id", "-u"), "0");
    docker("exec", id, "test", "-s", "/app/data/foodconnect.sqlite");
    assert.equal((await fetch(base + "/", { method: "HEAD" })).status, 200);
    const login = { username: "health-donor", password: "TrialDonor!42" };
    const registration = await call("/api/v1/register", {
      ...login,
      confirm: login.password,
      role: "Donor",
      phone: "+12025550101",
      address: "1 Example Lane",
    });
    assert.equal(registration.status, 200);
    assert.equal((await call("/api/v1/login", login)).status, 200);
    assert.equal((await state()).me.name, login.username);
    console.log("DEMO_ONLY=false: health 200, HEAD / 200, non-root SQLite signup and login passed");
    return;
  }
  assert(initial.demoOnly && initial.sim && !initial.chat);
  assert.equal(initial.actors.length, 22);
  const login = { username: "donor1", password: initial.demoPass };
  assert.equal((await call("/api/v1/login", login, "https://foreign.invalid")).status, 403);
  assert.equal((await call("/api/v1/login", login)).status, 200);
  assert.equal((await state()).me.name, login.username);
  console.log(
    "PORT=10000, derived HTTPS origin, Secure + HttpOnly cookies, valid login 200, foreign origin 403"
  );
  const draft = {
    kind: "post",
    title: "maggie",
    qty: "55 packs",
    expires: String(Date.now() + 3600000),
  };
  const review = await (await call("/api/v1/approval", draft)).json();
  assert(review.approval);
  const yes = await call("/api/v1/approval", { approval: review.approval, answer: "yes" });
  assert.equal(yes.status, 200);
  const posted = await yes.json();
  assert((await state()).meals.some((m) => m.id === posted.id && m.qty === draft.qty));
  docker("restart", id);
  await ready();
  assert.equal((await state()).me, null);
  assert.equal((await call("/api/v1/login", login)).status, 200);
  assert(!(await state()).meals.some((m) => m.id === posted.id));
  console.log(
    "Confirmed 55 packs. Restart cleared the demo session and test donation. Fresh login passed."
  );
}

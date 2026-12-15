import assert from "node:assert/strict";
import { performance } from "node:perf_hooks";
const base = process.env.TEST_URL || "http://127.0.0.1:8190";
async function user(username) {
  let jar = {};
  let csrf;
  async function call(path, params, expected = [200]) {
    const r = await fetch(base + path, {
      headers: {
        origin: base,
        cookie: Object.entries(jar)
          .map(([k, v]) => k + "=" + v)
          .join("; "),
        "x-csrftoken": csrf || "",
        accept: "application/json",
      },
      method: params ? "POST" : "GET",
      body: params ? new URLSearchParams(params) : undefined,
      signal: AbortSignal.timeout(path.includes("stream") ? 180000 : 15000),
    });
    for (const cookie of r.headers.getSetCookie()) {
      const [k, v] = cookie.split(";")[0].split("=");
      jar[k] = v;
    }
    assert.ok(expected.includes(r.status), r.status + path);
    return r;
  }
  async function state() {
    return (await call("/api/v1/state")).json();
  }
  const initial = await state();
  assert.ok(initial.sim);
  csrf = initial.csrf;
  const send = (action, args = {}, expected) => call("/api/v1/" + action, args, expected);
  await send("login", { username, password: initial.demoPass });
  const reader = (await call("/events/stream/")).body.getReader();
  await reader.read();
  return { state, send, reader };
}
const [donor, a, b, admin] = await Promise.all(["donor1", "ngo1", "ngo3", "admin"].map(user));
const clients = [donor, a, b, admin];
const ms = () => performance.now();
function report(label, times) {
  times.sort((a, b) => a - b);
  console.log(
    label,
    times.length,
    "p50",
    Math.round(times[Math.floor(times.length * 0.5)]),
    "p95",
    Math.round(times[Math.floor(times.length * 0.95)]),
    "max",
    Math.round(times.at(-1)),
    "ms"
  );
}
const cycles = [];
for (let i = 0; i < 10; i++) {
  const start = ms();
  const title = "Four person test " + Date.now();
  await donor.send("post", {
    title,
    qty: "20 servings",
    expires: Date.now() + 3600000,
    address: "Sample Street",
  });
  const data = await Promise.all(
    clients.map(async (c) => {
      await c.reader.read();
      return c.state();
    })
  );
  assert.ok(data.every((d) => d.meals.some((m) => m.title === title)));
  const id = data[1].meals.find((m) => m.title === title).id;
  const results = await Promise.all([a, b].map((c) => c.send("claim", { id }, [200, 409])));
  assert.deepEqual(results.map((r) => r.status).sort(), [200, 409]);
  const winner = results[0].ok ? a : b;
  await winner.send("collect", { id });
  await winner.send("feedback", { id, answer: "yes" });
  assert.ok((await donor.state()).meals.some((m) => m.id === id && m.feedback === 1));
  cycles.push(ms() - start);
}
report("Full lifecycle", cycles);
for (const count of [4, 8, 16, 32, 64]) {
  const times = [];
  const start = ms();
  await Promise.all(
    Array.from({ length: count }, async (_, i) => {
      for (let j = 0; j < 8; j++) {
        let t = ms();
        await clients[i % 4].state();
        times.push(ms() - t);
      }
    })
  );
  report(
    count + " concurrent, " + Math.round((times.length * 1000) / (ms() - start)) + " req/s",
    times
  );
}
await admin.send("reset");
for (const c of clients) await c.reader.cancel();

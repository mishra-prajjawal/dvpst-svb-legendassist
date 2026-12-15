import { chat } from "./src/lib/server/ai.js";
const state = { me: { role: "NGO", verified: true }, sim: true };
const fields = new FormData();
fields.set("message", "What should I pick up first and why?");
try {
  const res = await chat(
    state,
    fields,
    "test",
    [{ title: "Vegetable rice", qty: "20 servings", expires: Date.now() + 2700000 }],
    new AbortController().signal
  );
  console.log(res.status, res.headers.get("x-intent"), await res.text());
} catch (e) {
  console.error(e.status, e.code, e.param, e.error?.message?.slice(0, 200));
  process.exitCode = 1;
}

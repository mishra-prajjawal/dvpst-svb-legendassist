import test from "node:test";
import assert from "node:assert/strict";
import { hash, check, snapshot, transition, seed, bus } from "./src/lib/server/store.js";
import { recommend } from "./src/lib/server/assistant.js";
test("PBKDF2 salts and checks passwords", async () => {
  const saved = await hash("Secret234");
  assert.notEqual(saved, await hash("Secret234"));
  assert.equal(await check("Secret234", saved), true);
  assert.equal(await check("other", saved), false);
});
function fixture() {
  const db = seed();
  return (name) => ({ db, sim: true, me: db.one("select * from users where name=?", name) });
}
test("demo scopes and cache invalidation", () => {
  const actor = fixture();
  const admin = snapshot(actor("admin"));
  assert.equal(admin.users.length, 22);
  assert.equal(admin.meals.length, 40);
  const a = actor("ngo1");
  const before = snapshot(a);
  assert.equal(before, snapshot(a));
  assert.ok(before.meals.filter((m) => !m.ngo).every((m) => !m.phone && m.expires > Date.now()));
  assert.ok(snapshot(actor("ngo2")).meals.every((m) => !m.address && !m.phone));
  assert.equal(snapshot(actor("donor1")).users.length, 0);
  bus.emit("true");
  assert.notEqual(snapshot(a), before);
});
test("one winner, one collection, scoped survey", () => {
  const actor = fixture(),
    a = actor("ngo1"),
    b = actor("ngo3");
  const m = snapshot(a).meals.find((m) => !m.ngo);
  for (const user of ["ngo2", "admin", "donor1"])
    assert.throws(() => transition(actor(user), "claim", m.id));
  transition(a, "claim", m.id);
  assert.throws(() => transition(b, "claim", m.id));
  assert.throws(() => transition(b, "collect", m.id));
  transition(a, "collect", m.id);
  assert.throws(() => transition(a, "collect", m.id));
  assert.throws(() => transition(b, "feedback", m.id, "yes"));
  transition(a, "feedback", m.id, "yes");
  bus.emit("true");
  assert.ok(snapshot(a).meals.some((row) => row.id === m.id && row.feedback === 1));
});
test("no-key recommendations respect capacity, exclusions and role", async () => {
  const actor = fixture(),
    a = actor("ngo1");
  const enabled = process.env.ENABLE_AI;
  process.env.ENABLE_AI = "false";
  try {
    assert.deepEqual(await recommend(a, 1, []), { id: null, ai: false });
    const pick = await recommend(a, 50, []);
    assert.equal(pick.ai, false);
    assert.notEqual(pick.id, null);
    assert.notEqual((await recommend(a, 50, [pick.id])).id, pick.id);
    await assert.rejects(recommend(actor("ngo2"), 50, []));
  } finally {
    if (enabled === undefined) delete process.env.ENABLE_AI;
    else process.env.ENABLE_AI = enabled;
  }
});
test("conversation rolls off old pairs without splitting the latest turn", async () => {
  const { compact } = await import("./src/lib/server/ai.js");
  const history = Array.from({ length: 40 }, (_, i) => ({
    role: i % 2 ? "assistant" : "user",
    content: String(i) + "x".repeat(1700),
  }));
  assert.ok(compact(history));
  assert.ok(Buffer.byteLength(JSON.stringify(history)) <= 48000);
  assert.equal(history[0].role, "user");
  assert.ok(history.at(-1).content.startsWith("39"));
});

test("ambiguous help links stay inside the active role", async () => {
  const { shortcut } = await import("./src/lib/server/ai.js");
  assert.equal(shortcut("Donor", "I want to post my extra food"), "post");
  assert.equal(shortcut("Admin", "How do I review NGO approvals?"), "verify");
  assert.equal(shortcut("NGO", "Where are my active claims?"), "claims");
  assert.equal(shortcut("NGO", "Approve an account"), "help");
});

test("chat keeps available food out of active claims and history", async () => {
  const { pickupFacts } = await import("./src/lib/server/ai.js");
  const meal = { qty: "12 servings", expires: Date.now() + 900000 };
  const meals = [
    { ...meal, id: 1, title: "Rice" },
    { ...meal, id: 2, title: "Soup", ngo: 1 },
    { ...meal, id: 3, title: "Bread", ngo: 1, collected: 1 },
  ];
  assert.deepEqual(
    pickupFacts(meals, "claims", 0, true).activeClaims.map((x) => x.title),
    ["Soup"]
  );
  assert.deepEqual(
    pickupFacts(meals, "recommend", 20, true).availableUnclaimed.map((x) => x.title),
    ["Rice"]
  );
  assert.deepEqual(pickupFacts(meals, "history", 0, true), { collectedCount: 1 });
});
test("chat approval is scoped, replay safe and cancellable", async () => {
  const { approval } = await import("./src/lib/server/confirm.js");
  const actor = fixture(),
    d = actor("donor1");
  const call = (fields, sid = "a", l = d) => approval(l, sid, (k) => fields[k] || "");
  const fields = {
    kind: "post",
    title: "Soup",
    qty: "20 servings",
    expires: String(Date.now() + 60000),
  };
  const a = call(fields);
  const yes = { approval: a.approval, answer: "yes" };
  assert.throws(() => call(yes, "b"));
  assert.throws(() => call(fields, "c", actor("ngo1")));
  const result = call(yes);
  assert.deepEqual(call(yes), result);
  assert.equal(d.db.one("select count(*) n from meals").n, 41);
  const b = call(fields);
  call({ approval: b.approval, answer: "no" });
  assert.throws(() => call({ approval: b.approval, answer: "yes" }));
});
test("reply ratings remain scoped and separate from food surveys", async () => {
  const { rateReply } = await import("./src/lib/server/store.js");
  const actor = fixture(),
    d = actor("donor1");
  const fields = {
    turn: "abcd1234-1234-1234-1234-123456789012",
    vote: "-1",
    reason: "Other",
    comment: "Wrong match",
  };
  const get = (k) => fields[k];
  rateReply(d, get);
  assert.throws(() => rateReply(actor("ngo2"), get));
  fields.vote = "0";
  rateReply(actor("ngo1"), get);
  assert.equal(d.db.one("select count(*) n from chat_feedback").n, 1);
  rateReply(d, get);
  assert.equal(d.db.one("select count(*) n from chat_feedback").n, 0);
});

import { localIntent } from "./src/lib/intent.ts";
test("greetings and unknown messages do not trigger listing results", () => {
  for (const ngo of [false, true]) {
    for (const question of ["Hello", "Hello world", "Hi there!", "Hey FoodAssist"]) {
      assert.equal(localIntent(question, ngo), "greeting");
    }
    assert.equal(localIntent("unrecognized", ngo), "help");
    assert.equal(localIntent("Can you list options?", ngo), "options");
  }
  assert.equal(localIntent("My listings", false), "listings");
  assert.equal(localIntent("20 servings of pasta", false), "post");
  assert.equal(localIntent("My claims", true), "claims");
  assert.equal(localIntent("Find a pickup", true), "available");
});

import { donationDetails, expiryTime, daysInMonth } from "./src/lib/donation.ts";
test("month-only expiry retains the donor's month without inventing a deadline", () => {
  const request = "Donate 55 packs of maggie near expiry in  Jan 2027";
  for (const food of [undefined, { title: "maggie", qty: "55 packs" }]) {
    const { title, qty, hint } = donationDetails(request, food);
    assert.equal(title, "maggie");
    assert.equal(qty, "55 packs");
    assert.deepEqual(hint, { month: 1, year: 2027, day: "", time: "" });
    assert.equal(expiryTime(hint), "");
    hint.day = "15";
    assert.equal(expiryTime(hint), "");
    hint.time = "17:45";
    assert.equal(+expiryTime(hint), new Date(2027, 0, 15, 17, 45).getTime());
  }
  assert.equal(localIntent("55 packs of maggie", false), "post");
  const { hint } = donationDetails("2 packets of rice best before February 2028");
  assert.equal(daysInMonth(hint), 29);
  assert.equal(expiryTime({ ...hint, day: "30", time: "14:00" }), "");
  assert.equal(donationDetails("20 servings of pasta").title, "pasta");
  assert.equal(donationDetails("20 servings of pasta").hint, undefined);
});

test("packs are publishable after approval with a valid future deadline", async () => {
  const { approval } = await import("./src/lib/server/confirm.js");
  const donor = fixture()("donor1");
  const call = (fields) => approval(donor, "donor-session", (key) => fields[key] || "");
  const food = { kind: "post", title: "maggie", qty: "55 packs" };
  assert.throws(() => call(food));
  assert.throws(() => call({ ...food, expires: String(Date.now() - 60000) }));
  const expires = Date.now() + 86400000;
  const review = call({ ...food, expires: String(expires) });
  assert.equal(donor.db.one("select count(*) n from meals").n, 40);
  const result = call({ approval: review.approval, answer: "yes" });
  const meal = donor.db.one("select qty,expires from meals where id=?", result.id);
  assert.equal(meal.qty, "55 packs");
  assert.equal(meal.expires, expires);
});

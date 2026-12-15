import { enabled } from "./ai.js";
import { DatabaseSync } from "node:sqlite";
import { randomBytes, pbkdf2, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";
import { mkdirSync } from "node:fs";
import { error } from "@sveltejs/kit";
import { EventEmitter } from "node:events";
export const demoOnly = process.env.DEMO_ONLY === "true";
export const bus = new EventEmitter();
bus.setMaxListeners(100);
export const token = () => randomBytes(32).toString("hex");
const derive = promisify(pbkdf2);
export async function hash(password, salt = token()) {
  return salt + ":" + (await derive(password, salt, 600000, 32, "sha256")).toString("hex");
}
export async function check(password, stored) {
  const result = await hash(password, stored?.split(":")[0]);
  return !!stored && timingSafeEqual(Buffer.from(result), Buffer.from(stored));
}
function open(path) {
  const db = new DatabaseSync(path);
  db.exec(`pragma foreign_keys=on;
create table if not exists users(id integer primary key autoincrement,name text unique collate nocase,role text,pass text,phone text,address text,verified integer,banned integer default 0,doc blob);
create table if not exists meals(id integer primary key autoincrement,title text,qty text,expires integer,address text,donor integer references users,ngo integer references users,collected integer,feedback integer,created integer,photo blob);
create table if not exists chat_feedback(uid integer references users on delete cascade,turn text,vote integer,reason text,comment text,updated integer,primary key(uid,turn));
create index if not exists expiry on meals(expires);
create table if not exists sessions(key text primary key,uid integer references users on delete cascade,until integer);`);
  return {
    all: (sql, ...args) => db.prepare(sql).all(...args),
    one: (sql, ...args) => db.prepare(sql).get(...args),
    run: (sql, ...args) => db.prepare(sql).run(...args),
  };
}
let regular, demo;
export const demoPass = "FoodDemo!2026";
export function seed() {
  demo = open(":memory:");
  for (const [role, count] of [
    ["Admin", 2],
    ["Donor", 12],
    ["NGO", 8],
  ]) {
    for (let n = 1; n <= count; n++) {
      const name = role === "Admin" && n === 1 ? "admin" : role.toLowerCase() + n;
      demo.run(
        "insert into users(name,role,phone,address,verified) values(?,?,?,?,?)",
        name,
        role,
        "+120255501" + String(n).padStart(2, "0"),
        20 + n + " Orchard Lane, Meadow Park",
        Number(role !== "NGO" || ![2, 6, 8].includes(n))
      );
    }
  }
  const now = Date.now();
  for (let i = 0; i < 40; i++) {
    let date = new Date(now);
    date.setUTCDate(1);
    date.setUTCMonth(date.getUTCMonth() - (i % 6));
    const collected = i >= 16 ? +date : null;
    const donor = 3 + (i % 12);
    demo.run(
      "insert into meals(title,qty,expires,address,donor,ngo,collected,feedback,created) values(?,?,?,?,?,?,?,?,?)",
      [
        "Vegetable biryani",
        "Lentil soup",
        "Paneer wraps",
        "Herb pasta",
        "Chickpea curry",
        "Tomato rice",
        "Garden sandwiches",
      ][i % 7],
      12 + ((i * 7) % 39) + " servings",
      (collected || now) + 60000 * ([8, 9].includes(i) ? -120 : i ? 150 + i * 25 : 45),
      demo.one("select address from users where id=?", donor).address,
      donor,
      i < 10 ? null : [15, 17, 18, 19, 21][i >= 16 ? i % 4 : i === 15 ? 1 : i % 5],
      collected,
      collected && i % 4 ? Number(i % 7 !== 0) : null,
      (collected || now) - (i + 15) * 60000
    );
  }
  return demo;
}
export function context(cookies) {
  const sim = demoOnly || cookies.get("fc_demo") === "true";
  if (!sim && !regular) {
    mkdirSync("data", { recursive: true });
    regular = open("data/foodconnect.sqlite");
  }
  const db = sim ? demo || seed() : regular;
  const key = sim ? "demo_sid" : "sid";
  const me = db.one(
    "select users.* from sessions join users on uid=id where key=? and until>? and banned=0",
    cookies.get(key) || "",
    Date.now()
  );
  return { db, sim, key, me };
}
export const servings = (q) => (/^\d+\s*(servings?|meals?|portions?)?$/i.test(q) ? parseInt(q) : 0);
// Private projections are keyed by database and user. Never cache CSRF tokens.
const cache = new Map();
bus.on("true", () => cache.delete(true));
bus.on("false", () => cache.delete(false));
export function snapshot(state) {
  const { sim, me, db } = state;
  const now = Date.now();
  let layer = cache.get(sim);
  if (!layer || layer.db !== db || layer.until <= now) {
    const next = db.one(
      "select min(expires) as expiry from meals where ngo is null and expires>?",
      now
    ).expiry;
    layer = { db, until: Math.min(now + 15000, next || Infinity), views: new Map() };
    cache.set(sim, layer);
  }
  const id = me?.id || 0;
  if (!layer.views.has(id)) {
    if (layer.views.size >= 32) layer.views.clear();
    layer.views.set(id, project(state));
  }
  return layer.views.get(id);
}
function project({ db, sim, me }) {
  const admin = me?.role === "Admin",
    ngo = me?.role === "NGO";
  const now = Date.now();
  const users = db.all("select id,name,role,verified,banned,doc is not null as hasDoc from users");
  const rows = db.all(
    "select m.id,title,qty,expires,m.address,donor,ngo,collected,feedback,created,photo is not null as photo,u.name as author,u.phone from meals m join users u on u.id=m.donor order by created desc"
  );
  const saved = rows.filter((m) => m.collected);
  const leaders = users
    .filter((u) => u.role === "Donor")
    .map((u) => ({
      name: u.name,
      score: saved
        .filter((m) => m.donor === u.id)
        .reduce((v, m) => v + Math.max(10, parseInt(m.qty) || 0), 0),
    }))
    .sort((a, b) => b.score - a.score);
  const months = Array.from({ length: 6 }, (_, i) => {
    const d = new Date(now);
    d.setUTCDate(1);
    d.setUTCMonth(d.getUTCMonth() - 5 + i);
    const month = d.toISOString().slice(0, 7);
    return {
      month,
      total: saved.reduce(
        (v, m) => v + (new Date(m.collected).toISOString().startsWith(month) ? servings(m.qty) : 0),
        0
      ),
    };
  });
  const rated = saved.filter((m) => m.feedback !== null);
  const meals = me
    ? rows
        .filter(
          (m) => admin || (ngo ? m.ngo === me.id || (!m.ngo && m.expires > now) : m.donor === me.id)
        )
        .map((m) => ({
          ...m,
          phone: ngo && m.ngo === me.id ? m.phone : null,
          address: ngo && !me.verified ? null : m.address,
        }))
    : [];
  return {
    chat: enabled(),
    sim,
    demoOnly,
    me: me
      ? { id: me.id, name: me.name, role: me.role, verified: me.verified, address: me.address }
      : null,
    actors: sim
      ? users
          .filter((u) => !u.banned)
          .sort(
            (a, b) =>
              Number(![1, 3, 15, 16].includes(a.id)) - Number(![1, 3, 15, 16].includes(b.id))
          )
      : [],
    demoPass: sim ? demoPass : null,
    users: admin ? users : [],
    meals,
    leaders,
    months,
    total: saved.reduce((v, m) => v + servings(m.qty), 0),
    members: users.filter((u) => u.role !== "Admin").length,
    quality: rated.length
      ? Math.round((100 * rated.filter((m) => m.feedback).length) / rated.length)
      : null,
  };
}
export function transition({ db, me }, action, id, answer) {
  if (me?.role !== "NGO" || !me.verified) error(403, "Verification required");
  const now = Date.now();
  let result;
  if (action === "claim")
    result = db.run(
      "update meals set ngo=? where id=? and ngo is null and expires>?",
      me.id,
      id,
      now
    );
  else if (action === "collect")
    result = db.run(
      "update meals set collected=? where id=? and ngo=? and collected is null",
      now,
      id,
      me.id
    );
  else if (action === "feedback" && ["yes", "no"].includes(answer))
    result = db.run(
      "update meals set feedback=? where id=? and ngo=? and collected is not null",
      Number(answer === "yes"),
      id,
      me.id
    );
  if (!result?.changes) error(409, "This pickup has changed. Please check the updated list.");
}

export function rateReply({ me, db }, get) {
  if (!me || !(me.role === "Donor" || (me.role === "NGO" && me.verified))) error(403);
  const turn = get("turn"),
    vote = get("vote"),
    reason = get("reason"),
    comment = get("comment");
  if (
    !/^[a-f0-9-]{36}$/i.test(turn) ||
    !["0", "1", "-1"].includes(vote) ||
    comment.length > 500 ||
    (vote === "-1" &&
      !["Incorrect information", "Wrong listing", "Not helpful", "Other"].includes(reason))
  )
    error(400, "Invalid feedback.");
  if (vote === "0") db.run("delete from chat_feedback where uid=? and turn=?", me.id, turn);
  else
    db.run(
      "insert or replace into chat_feedback values(?,?,?,?,?,?)",
      me.id,
      turn,
      Number(vote),
      vote === "-1" ? reason : "",
      vote === "-1" ? comment : "",
      Date.now()
    );
}

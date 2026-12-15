import { chat, forget } from "$lib/server/ai.js";
import { json, error } from "@sveltejs/kit";
import { snapshot, seed, bus, transition, hash, check, token, demoPass } from "$lib/server/store";
import { recommend } from "$lib/server/assistant";
export function GET({ locals: l, params, url }) {
  const id = Number(url.searchParams.get("id"));
  if (params.action === "state") return json({ ...snapshot(l), csrf: l.csrf });
  if (params.action === "document" && l.me?.role === "Admin") {
    const file = l.db.one("select doc from users where id=?", id)?.doc;
    if (file)
      return new Response(file, {
        headers: {
          "Content-Disposition": 'attachment; filename="registration.pdf"',
          "Content-Type": "application/pdf",
        },
      });
  }
  if (
    params.action === "photo" &&
    l.me &&
    (l.me.verified || l.me.role === "Admin") &&
    snapshot(l).meals.some((m) => m.id === id)
  ) {
    const file = l.db.one("select photo from meals where id=?", id)?.photo;
    if (file)
      return new Response(file, {
        headers: {
          "Content-Type": file[0] === 137 ? "image/png" : "image/jpeg",
          "X-Content-Type-Options": "nosniff",
        },
      });
  }
  error(404);
}
async function file(f, pdf = false) {
  if (!f?.size) return null;
  if (f.size > 5242880) error(400, "Choose a file up to 5 MB.");
  const buf = Buffer.from(await f.arrayBuffer());
  if (
    pdf
      ? !buf.subarray(0, 5).equals(Buffer.from("%PDF-"))
      : !["89504e47", "ffd8ff"].some((p) => buf.toString("hex", 0, 4).startsWith(p))
  )
    error(400, pdf ? "Choose a PDF." : "Choose a JPEG or PNG.");
  return buf;
}
async function readFields(request) {
  if (request.headers.get("content-type")?.split(";")[0] !== "application/json")
    return request.formData();
  const fields = await request.json().catch(() => null);
  if (!fields || typeof fields !== "object" || Array.isArray(fields)) error(400, "Invalid fields.");
  const form = new FormData();
  for (const [key, value] of Object.entries(fields)) {
    if (typeof value !== "string") error(400, "Invalid field.");
    form.set(key, value);
  }
  return form;
}
export async function POST({ request, locals: l, params: { action }, cookies }) {
  const { me, sim, db, key, opts } = l;
  const f = await readFields(request);
  const get = (k) => String(f.get(k) ?? "").trim();
  const name = get("username"),
    pw = String(f.get("password") || ""),
    id = Number(get("id"));
  const clear = () => {
    forget(cookies.get(key));
    db.run("delete from sessions where key=? or until<?", cookies.get(key) || "", Date.now());
    cookies.delete(key, { path: "/" });
  };
  switch (action) {
    case "login": {
      const u = db.one("select * from users where name=?", name);
      const valid = sim ? pw === demoPass : await check(pw, u?.pass);
      if (!valid || !u || u.banned)
        error(400, "Check your username and password or account status.");
      clear();
      const sid = token();
      db.run("insert into sessions values(?,?,?)", sid, u.id, Date.now() + 86400000);
      cookies.set(key, sid, opts);
      break;
    }
    case "logout":
      clear();
      break;
    case "reset":
      if (!sim) error(403);
      clear();
      seed();
      break;
    case "register": {
      const role = get("role");
      if (sim || me) error(403);
      if (get("address").length > 400 || get("phone").length > 40 || pw.length > 256)
        error(400, "Shorten your details.");
      if (
        !/^[\w.@+-]{1,100}$/.test(name) ||
        !["NGO", "Donor"].includes(role) ||
        !get("phone") ||
        !get("address")
      )
        error(400, "Complete your contact details and use a username without spaces.");
      if (
        pw.length < 8 ||
        /^\d+$/.test(pw) ||
        pw !== f.get("confirm") ||
        ["password", "password123"].includes(pw.toLowerCase())
      )
        error(400, "Choose a stronger password and confirm it.");
      const doc = role === "NGO" ? await file(f.get("document"), true) : null;
      if (role === "NGO" && !doc) error(400, "Attach a registration PDF.");
      const pass = await hash(pw);
      if (db.one("select id from users where name=?", name)) error(409, "Username already in use.");
      db.run(
        "insert into users(name,role,phone,address,pass,verified,doc) values(?,?,?,?,?,?,?)",
        name,
        role,
        get("phone"),
        get("address"),
        pass,
        Number(role === "Donor"),
        doc
      );
      break;
    }
    case "post": {
      if (me?.role !== "Donor") error(403);
      const expires = Number(get("expires"));
      const photo = sim ? null : await file(f.get("photo"));
      if (
        get("title").length > 120 ||
        get("address").length > 400 ||
        !get("title") ||
        !/^\d{1,6}( servings?| meals?| portions?| kg| packets?)?$/i.test(get("qty")) ||
        !parseInt(get("qty")) ||
        !get("address") ||
        !Number.isSafeInteger(expires) ||
        expires <= Date.now()
      )
        error(400, "Enter food, positive quantity, a future expiry and pickup address.");
      db.run(
        "insert into meals(title,qty,expires,address,donor,created,photo) values(?,?,?,?,?,?,?)",
        get("title"),
        get("qty"),
        expires,
        get("address"),
        me.id,
        Date.now(),
        photo
      );
      break;
    }
    case "chat":
      try {
        return await chat(l, f, cookies.get(key), snapshot(l).meals, request.signal);
      } catch (e) {
        if (e.status === 400 || e.status === 403 || e.status === 429)
          error(
            e.status,
            "Try a shorter FoodConnect question without personal details, or use the pickup guide."
          );
        error(503, "Chat unavailable. The pickup guide still works.");
      }
    case "recommend":
      return json(await recommend(l, Number(get("capacity")), get("skip").split(",").map(Number)));
    case "verify":
    case "reject":
    case "ban": {
      if (me?.role !== "Admin" || id === me.id) error(403);
      const sql = {
        verify: "update users set verified=1 where role='NGO' and verified=0 and id=?",
        reject: "delete from users where role='NGO' and verified=0 and id=?",
        ban: "update users set banned=1-banned where role!='Admin' and id=?",
      };
      if (!db.run(sql[action], id).changes) error(409, "This account has changed.");
      if (action === "ban") db.run("delete from sessions where uid=?", id);
      break;
    }
    case "claim":
    case "collect":
    case "feedback":
      transition(l, action, id, get("answer"));
      break;
    default:
      error(404);
  }
  if (!["login", "logout"].includes(action)) bus.emit(String(sim));
  return json({ ok: true });
}

import { error } from "@sveltejs/kit";
import { token, transition, snapshot, bus } from "./store.js";
const pending = new Map();
function validateDonation(fields) {
  const { title, qty, address } = fields,
    expires = Number(fields.expires);
  if (
    !title ||
    title.length > 120 ||
    !address ||
    address.length > 400 ||
    !/^\d{1,6}( servings?| meals?| portions?| kg| pack(?:et)?s?)?$/i.test(qty) ||
    !parseInt(qty) ||
    !Number.isSafeInteger(expires) ||
    expires <= Date.now()
  )
    error(400, "Enter food, positive quantity, a future expiry and pickup address.");
  return { title, qty, address, expires };
}
export function publish({ me, db }, fields, photo = null) {
  if (me?.role !== "Donor") error(403);
  const { title, qty, address, expires } = validateDonation(fields);
  return Number(
    db.run(
      "insert into meals(title,qty,expires,address,donor,created,photo) values(?,?,?,?,?,?,?)",
      title,
      qty,
      expires,
      address,
      me.id,
      Date.now(),
      photo
    ).lastInsertRowid
  );
}
export function approval(l, sid, get) {
  if (!l.me || !sid) error(401);
  const kind = get("kind"),
    key = get("approval");
  if (!key) {
    const id = Number(get("id"));
    const meal = snapshot(l).meals.find((m) => m.id === id);
    if (
      kind === "post"
        ? l.me.role !== "Donor"
        : l.me.role !== "NGO" ||
          !l.me.verified ||
          !meal ||
          meal.collected ||
          (kind === "claim"
            ? meal.ngo || meal.expires <= Date.now()
            : kind !== "collect" || meal.ngo !== l.me.id)
    )
      error(409, "This action is unavailable.");
    const draft =
      kind === "post"
        ? {
            title: get("title"),
            qty: get("qty"),
            address: get("address") || l.me.address,
            expires: get("expires"),
          }
        : {
            title: meal.title,
            qty: meal.qty,
            address: meal.address,
            expires: String(meal.expires),
          };
    if (kind === "post") validateDonation(draft);
    const approval = token();
    if (pending.size >= 128) pending.delete(pending.keys().next().value);
    pending.set(approval, { kind, draft, id, sid, until: Date.now() + 600000 });
    return { approval, draft, kind };
  }
  const a = pending.get(key);
  if (!a || a.sid !== sid || a.until < Date.now())
    error(409, "Confirmation expired. Review again.");
  if (a.result) return a.result;
  if (get("answer") !== "yes") {
    pending.delete(key);
    return { cancelled: true };
  }
  let id = a.id;
  if (a.kind === "post") id = publish(l, a.draft);
  else transition(l, a.kind, id);
  a.result = { id, kind: a.kind };
  bus.emit(String(l.sim));
  return a.result;
}

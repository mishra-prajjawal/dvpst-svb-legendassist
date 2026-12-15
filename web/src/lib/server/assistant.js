import { snapshot, servings } from "./store.js";
import { error } from "@sveltejs/kit";
import { reserve, decide } from "./ai.js";
export async function recommend(state, capacity, skip) {
  if (state.me?.role !== "NGO" || !state.me.verified) error(403);
  const options = snapshot(state)
    .meals.filter(
      (m) =>
        !m.ngo &&
        !skip.includes(m.id) &&
        (!capacity || (servings(m.qty) > 0 && servings(m.qty) <= capacity))
    )
    .sort((a, b) => a.expires - b.expires)
    .slice(0, 8);
  const fallback = { id: options[0]?.id ?? null, ai: false };
  if (options.length < 2) return fallback;
  try {
    const client = await reserve();
    if (!client) return fallback;
    const id = Number(
      await decide(
        client,
        {
          capacity,
          options: options.map((m) => ({
            id: m.id,
            servings: servings(m.qty),
            minutes: Math.ceil((m.expires - Date.now()) / 60000),
          })),
        },
        "pickup",
        "Prioritize imminent deadlines then serving count within capacity.",
        options.map((m) => ({ value: String(m.id), description: "Pickup " + m.id }))
      )
    );
    if (
      options.some((m) => m.id === id && m.expires > Date.now()) &&
      state.db.one("select id from meals where id=? and ngo is null", id)
    )
      return { id, ai: true };
  } catch {}
  return fallback;
}

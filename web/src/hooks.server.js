import { redirect, error } from "@sveltejs/kit";
import { demoOnly, context, token } from "$lib/server/store";
export async function handle({ event, resolve }) {
  const { cookies, url, request } = event;
  const opts = { path: "/", sameSite: "lax", httpOnly: true, secure: url.protocol === "https:" };
  const mode = url.searchParams.get("demo");
  if (request.method === "GET" && ["true", "false"].includes(mode)) {
    cookies.set("fc_demo", String(demoOnly || mode === "true"), opts);
    url.searchParams.delete("demo");
    redirect(303, "/" + url.pathname.replace(/^\/+/, "") + url.search);
  }
  const state = context(cookies);
  const name = state.key + "_csrf";
  const csrf = cookies.get(name) || token();
  if (
    request.method === "POST" &&
    (request.headers.get("sec-fetch-site") === "cross-site" ||
      !cookies.get(name) ||
      request.headers.get("x-csrftoken") !== csrf)
  )
    error(403, "Refresh this page and try again.");
  if (!cookies.get(name)) cookies.set(name, csrf, opts);
  event.locals = { ...state, csrf, opts };
  const response = await resolve(event);
  response.headers.set("cache-control", "private,no-store");
  return response;
}

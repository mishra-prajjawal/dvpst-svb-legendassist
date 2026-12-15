import { error, redirect } from "@sveltejs/kit";
import { snapshot } from "$lib/server/store";
import { readFileSync } from "node:fs";
export const trailingSlash = "always";
export function load({ locals: l, params, url }) {
  const path = url.pathname.replace(/^\/+|\/+$/g, "");
  const role = l.me?.role;
  const home = { Admin: "admin-panel", Donor: "donations/donor", NGO: "donations/ngo" }[role];
  if (path === "dashboard" || path === "d") redirect(303, home ? "/" + home + "/" : "/login/");
  if (path === "signup" && l.sim) redirect(303, "/login/");
  if (!["", "login", "signup", "docs"].includes(path)) {
    if (
      ![
        "admin-panel",
        "donations/ngo",
        "donations/donor",
        "donations/post",
        "analytics/report",
      ].includes(path) &&
      !/^donations\/feedback\/\d+$/.test(path)
    )
      error(404, "Page not found");
    if (!role) redirect(303, "/login/");
    if (
      path !== home &&
      path !== "analytics/report" &&
      !(role === "Donor" && path === "donations/post") &&
      !(role === "NGO" && path.startsWith("donations/feedback/"))
    )
      error(403, "This page belongs to another role.");
  }
  const docs = ["architecture", "er_diagram", "dfd_diagrams", "codebase_guide"];
  const doc = url.searchParams.get("doc") || docs[0];
  return {
    path,
    csrf: l.csrf,
    ...snapshot(l),
    docs,
    content:
      path === "docs" && docs.includes(doc)
        ? readFileSync(
            process.cwd().endsWith("/web") ? "../docs/" + doc + ".md" : "docs/" + doc + ".md",
            "utf8"
          )
        : "",
    role: url.searchParams.get("role") === "NGO" ? "NGO" : "Donor",
  };
}

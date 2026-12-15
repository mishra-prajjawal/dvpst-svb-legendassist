export type Meal = {
  id: number;
  title: string;
  qty: string;
  address: string;
  author: string;
  expires: number;
  created: number;
  ngo: number | null;
  collected: number | null;
  feedback: number | null;
  phone: string | null;
  photo: number;
};
export type Account = {
  name: string;
  id: number;
  role: string;
  banned: number;
  verified: number;
  address: string;
  hasDoc: number;
};
export type State = {
  chat: boolean;
  path: string;
  role: string;
  sim: boolean;
  demoOnly: boolean;
  me: Account | null;
  csrf: string;
  actors: Account[];
  users: Account[];
  demoPass: string;
  meals: Meal[];
  leaders: { name: string; score: number }[];
  months: { month: string; total: number }[];
  members: number;
  total: number;
  quality: number | null;
  docs: string[];
  content: string;
};
export async function post(
  action: string,
  csrf: string,
  fields: FormData | Record<string, string> = {}
) {
  // Keep multipart only for real files. Forwarding proxies can rewrite form origins.
  const upload =
    fields instanceof FormData && [...fields.values()].some((v) => typeof v !== "string" && v.size);
  const headers = new Headers({ "x-csrftoken": csrf, accept: "application/json" });
  if (!upload) headers.set("content-type", "application/json");
  const body = upload
    ? (fields as FormData)
    : JSON.stringify(
        fields instanceof FormData
          ? Object.fromEntries([...fields].filter(([, v]) => typeof v === "string"))
          : fields
      );
  const r = await fetch("/api/v1/" + action, {
    method: "POST",
    headers,
    body,
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.message || "Please refresh and try again.");
  return data;
}

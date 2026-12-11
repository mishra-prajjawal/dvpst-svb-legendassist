import * as v from "valibot";
import type { components } from "../../../contracts/client";

const origin = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";
const sandboxPreview = origin === "/api";
export const institutionSchema = v.object({ id: v.string(), display_name: v.string(), city: v.string(), country: v.string() });
export const institutionsSchema = v.array(institutionSchema);
export const loginSchema = v.object({ expires_at: v.string(), token: v.string() });
export const sessionSchema = v.object({ expires_at: v.string() });
export type Institution = components["schemas"]["Institution"];
export type JobInput = components["schemas"]["JobInput"];
export class ApiError extends Error {
  constructor(public status: number, public retryAfter?: string | null) { super("Request failed"); }
}

export async function api(path: string, options: { token?: string; body?: unknown; key?: string;
  method?: string; signal?: AbortSignal; stream?: boolean } = {}) {
  if (!origin) throw new ApiError(503);
  const { token, body, key, signal, stream } = options;
  const headers: Record<string, string> = {};
  if (token) headers[sandboxPreview ? "X-Credevia-Session" : "Authorization"] = `Bearer ${token}`;
  if (key) headers["Idempotency-Key"] = key;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(origin + path, {
    headers, credentials: sandboxPreview ? "same-origin" : "omit", redirect: "error", cache: "no-store",
    method: options.method ?? (body === undefined ? "GET" : "POST"),
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: stream ? signal : signal ? AbortSignal.any([signal, AbortSignal.timeout(8000)]) : AbortSignal.timeout(8000),
  });
  if (!response.ok) throw new ApiError(response.status, response.headers.get("Retry-After"));
  return response;
}

export async function read<T extends v.GenericSchema>(path: string, schema: T, options?: Parameters<typeof api>[1]) {
  return v.parse(schema, await (await api(path, options)).json());
}

export function describe(error: unknown) {
  if (error instanceof ApiError && error.status === 429) return `Too many requests. Try again${/^\d+$/.test(error.retryAfter ?? "") ? ` in ${error.retryAfter} seconds` : " shortly"}.`;
  if (error instanceof ApiError && error.status === 401) return "Your test access could not be verified. Sign in to continue.";
  if (error instanceof ApiError && error.status === 404) return "This plan is unavailable.";
  return "The service is unavailable. Try again or view the example.";
}

export function safeLink(value?: string | null) {
  try {
    const url = new URL(value ?? "");
    return url.protocol === "https:" && !url.username && !url.password ? url.href : undefined;
  } catch { return undefined; }
}

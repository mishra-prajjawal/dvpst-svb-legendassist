import * as v from "valibot";
import { api, read } from "./api";

const stage = v.picklist(["APPLICATION", "FINAL_DOCUMENTS"]);
const academic = v.picklist(["STUDYING", "RESULTS_PENDING", "COMPLETION_CONFIRMED", "AWARDED", "UNKNOWN"]);
const evidence = v.object({ id: v.string(), sourceVersionId: v.string(), title: v.string(),
  institution: v.string(), url: v.string(), retrievedAt: v.string(), scopeLabel: v.string(),
  passage: v.string(), language: v.optional(v.string()) });
export const planSchema = v.object({
  schemaVersion: v.literal(1),
  outcome: v.picklist(["ROUTE_AVAILABLE", "ROUTE_WITH_REQUIREMENTS", "WAIT_FOR_AWARD", "ASK_ADMISSIONS"]),
  context: v.object({ sourceName: v.string(), destinationName: v.string(), stage, academicStatus: v.nullish(academic) }),
  document: v.nullish(v.object({ officialName: v.string(), meaning: v.string(), issuer: v.string() })),
  primaryAction: v.object({ kind: v.picklist(["REQUEST_DOCUMENT", "OPEN_REQUIREMENTS", "CONTACT_ADMISSIONS"]), url: v.nullish(v.string()) }),
  materialConditions: v.array(v.object({ text: v.string(), evidenceIds: v.array(v.string()) })),
  steps: v.array(v.object({ id: v.string(), title: v.string(), detail: v.string(), evidenceIds: v.array(v.string()) })),
  evidence: v.array(evidence), scopeSummary: v.string(), checkedAt: v.string(), engineVersion: v.string(),
  clarification: v.nullish(v.literal("BACHELOR_DEGREE")),
});
export const jobSchema = v.object({ job_id: v.string(), state: v.picklist(["QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELED", "EXPIRED"]),
  last_event_seq: v.number(), expires_at: v.string(), poll_after_ms: v.optional(v.number()), plan: v.nullish(planSchema) });
export const eventSchema = v.object({ v: v.literal(1), seq: v.number(), job_id: v.string(),
  type: v.picklist(["accepted", "completed", "failed", "canceled", "expired"]), timestamp: v.string() });
export type Plan = v.InferOutput<typeof planSchema>;
export type Job = v.InferOutput<typeof jobSchema>;

export function readJob(path: string, options: Parameters<typeof api>[1]) {
  return read(path, jobSchema, options);
}

export async function watch(jobId: string, token: string, after: number, signal: AbortSignal,
  onEvent: (event: v.InferOutput<typeof eventSchema>) => void) {
  const response = await api(`/v1/jobs/${jobId}/events?after=${after}`, { token, signal, stream: true });
  if (!response.body || !response.headers.get("Content-Type")?.startsWith("text/event-stream")) throw new Error("Expected event stream");
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let pending = "";
  let lines: string[] = [];
  let frameLength = 0;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      pending += decoder.decode(value, { stream: true });
      let lineEnd: number;
      while ((lineEnd = pending.indexOf("\n")) !== -1) {
        const line = pending.slice(0, lineEnd).replace(/\r$/, "");
        pending = pending.slice(lineEnd + 1);
        frameLength += line.length + 1;
        if (frameLength > 65536) throw new Error("Event too large");
        if (line.startsWith("data:")) lines.push(line.slice(5).replace(/^ /, ""));
        if (line === "") {
          if (lines.length) {
            const event = v.parse(eventSchema, JSON.parse(lines.join("\n")));
            if (event.job_id !== jobId) throw new Error("Mismatched event");
            if (event.seq > after) {
              if (event.seq !== after + 1) throw new Error("Event sequence gap");
              after = event.seq;
              onEvent(event);
              if (event.type !== "accepted") return;
            }
          }
          lines = [];
          frameLength = 0;
        }
      }
      if (pending.length + frameLength > 65536) throw new Error("Event too large");
    }
  } finally { await reader.cancel().catch(() => {}); }
}

import type { JobInput } from "./api";

export const stageLabels = {
  APPLICATION: "Applying now",
  FINAL_DOCUMENTS: "Sending final documents",
} satisfies Record<JobInput["stage"], string>;

export const statusLabels = {
  STUDYING: "Still studying",
  RESULTS_PENDING: "Waiting for results",
  COMPLETION_CONFIRMED: "Completed all requirements",
  AWARDED: "Degree formally awarded",
  UNKNOWN: "I don’t know",
} satisfies Record<JobInput["academic_status"], string>;

const sourcePattern = /\b(?:study(?:ing)? at|studied at|graduated from|from|at)\s+([^.!?;\n]+?)(?=\s+(?:and|but|with|in my|this year|for my|applying)\b|[,\n.!?;]|$)/i;
const destinationPattern = /\b(?:appl(?:y|ying|ied)\b[^.!?;\n]*?\b(?:to|at)|admitted to|enroll(?:ing)? at)\s+([^.!?;\n]+?)(?=\s+(?:and|but|with|this year|for my)\b|[,\n.!?;]|$)/i;

function institutionHint(text?: string) {
  const value = text?.trim();
  // Avoid sending unbounded clauses, contact details, or identifiers as lookup hints.
  return value && /^[\p{L}][\p{L}\p{M} '&()\u2019-]{1,78}$/u.test(value) ? value : undefined;
}

export function interpretCase(question: string) {
  const destination = destinationPattern.exec(question);
  const source = sourcePattern.exec(destination ? question.slice(0, destination.index) : question);
  const academic: JobInput["academic_status"] | null = /\b(?:awaiting|waiting (?:on|for))\b[^.!?;]{0,22}\bresults?\b|\bresults?\b[^.!?;]{0,22}\b(?:pending|not (?:yet )?declared|not (?:yet )?released)\b/i.test(question)
    ? "RESULTS_PENDING"
    : /\b(?:degree (?:has been|was|is) (?:formally )?(?:conferred|awarded))\b/i.test(question)
      ? "AWARDED"
      : /\bi(?: have|'ve|’ve)? completed all (?:course|degree )?requirements\b/i.test(question)
        ? "COMPLETION_CONFIRMED"
        : /\b(?:in my final year|final-year student|still studying|i(?: am|'m|’m) studying)\b/i.test(question)
          ? "STUDYING" : null;
  const final = /\b(?:after (?:admission|accepting)|accepted (?:my|the|an) offer|enroll(?:ment|ing)|matriculation|sending final documents|credential verification)\b/i.test(question);
  const applying = /\b(?:applying|application (?:deadline|review)|preparing (?:an|my) application|apply (?:now|to|for))\b/i.test(question);
  const stage: JobInput["stage"] | null = final === applying ? null : final ? "FINAL_DOCUMENTS" : "APPLICATION";
  return {
    sourceHint: institutionHint(source?.[1]),
    destinationHint: institutionHint(destination?.[1]),
    academic,
    stage,
  };
}

export function mentionedDocument(message: string) {
  return /\b(?:semester marksheets?|final-year marksheets?|consolidated marksheets?|marksheets?|unofficial transcripts?|official transcripts?|transcripts?|provisional (?:degree )?certificates?|(?:final |original )?degree certificates?|(?:course )?completion (?:letters?|certificates?))\b/i
    .exec(message)?.[0].toLowerCase();
}

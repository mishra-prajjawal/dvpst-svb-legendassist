import { safeLink } from "./api";
import type { Plan } from "./job-api";

export function Result({ plan, headingLevel = 1 }: { plan: Plan; headingLevel?: 1 | 3 }) {
  const Heading = headingLevel === 1 ? "h1" : "h3";
  const title = {
    ROUTE_AVAILABLE: `Request your ${plan.document?.officialName ?? "document"}`,
    ROUTE_WITH_REQUIREMENTS: "Check the requirements for your document",
    WAIT_FOR_AWARD: "Wait for formal proof of your degree award",
    ASK_ADMISSIONS: plan.steps.some((step) => step.id === "discovered-recipient")
      ? (plan.context.stage === "APPLICATION" ? "What to submit with your application" : "How to submit your final records")
      : plan.primaryAction.kind === "OPEN_REQUIREMENTS" ? "How to request your records" : "Confirm which document your program requires",
  }[plan.outcome];
  const action = safeLink(plan.primaryAction.url);
  const sources = new Map(plan.evidence.map((source) => [source.id, source]));
  return <>
    <Heading>{title}</Heading>
    <p className="muted">{plan.context.sourceName} → {plan.context.destinationName}<br />
      {plan.context.stage === "APPLICATION" ? "Application stage" : "Final documents"} · Checked{" "}
      <time dateTime={plan.checkedAt}>{plan.checkedAt.slice(0, 10)}</time>
    </p>
    <p>{plan.scopeSummary}</p>
    {plan.materialConditions.length > 0 && <section className="panel"><h2>Requirements</h2>
      <ul>{plan.materialConditions.map((condition, index) => <li key={index}>{condition.text}</li>)}</ul></section>}
    {action && <p><a className="button primary" href={action} rel="noreferrer">Open official instructions</a></p>}
    {plan.steps.length > 0 && <section><h2>Next steps</h2><ol>{plan.steps.map((step) =>
      <li key={step.id}><strong>{step.title}</strong>{step.detail.split("\n\n").map((passage, index) =>
        <p key={index}>{passage}</p>)}{step.evidenceIds.map((id) => {
          const source = sources.get(id);
          const url = safeLink(source?.url);
          return url && <a key={id} href={url} rel="noreferrer">Official source for this step</a>;
        })}</li>)}</ol></section>}
    {plan.evidence.length > 0 && <details><summary>Sources ({plan.evidence.length})</summary><ul>{plan.evidence.map((source) => {
      const url = safeLink(source.url);
      return <li key={source.id}>{url ? <a href={url} rel="noreferrer">{source.institution}</a> : source.institution}
        {" · "}<time dateTime={source.retrievedAt}>{source.retrievedAt.slice(0, 10)}</time><p>{source.passage}</p></li>;
    })}</ul></details>}
  </>;
}

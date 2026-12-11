"use client";

import { lazy, Suspense, useEffect, useId, useReducer, useRef, useState } from "react";
import * as v from "valibot";
import { api, ApiError, describe, institutionSchema, institutionsSchema, loginSchema, read, safeLink, sessionSchema,
  type Institution, type JobInput } from "./api";
import { interpretCase, mentionedDocument, stageLabels, statusLabels } from "./case-intake";
import { ChatFrame, type Turn } from "./chat-frame";
import type { Job, Plan } from "./job-api";

const PickerBox = lazy(() => import("./picker-box"));
const Result = lazy(() => import("./result").then(({ Result }) => ({ default: Result })));
const storageKey = "credevia.tab.v1";
const cache = new Map<string, { expires: number; list: Institution[] }>();
const allowedSession = loginSchema;
type Session = v.InferOutput<typeof allowedSession>;
const draftSchema = v.object({ source: v.nullable(institutionSchema), destination: v.nullable(institutionSchema),
  stage: v.nullable(v.picklist(["APPLICATION", "FINAL_DOCUMENTS"])),
  academic: v.picklist(["STUDYING", "RESULTS_PENDING", "COMPLETION_CONFIRMED", "AWARDED", "UNKNOWN"]) });
type Draft = v.InferOutput<typeof draftSchema>;
type State = { step: "intake" | "institutions" | "situation" | "login" | "working" | "plan"; draft: Draft;
  session: Session | null; job: Job | null; error: string; notice: string; busy: boolean; deviceClear: boolean };
type Event = Partial<State>;
const initial: State = { step: "intake", draft: { source: null, destination: null, stage: null, academic: "UNKNOWN" },
  session: null, job: null, error: "", notice: "", busy: false, deviceClear: false };
const terminal = (job: Job) => job.state !== "QUEUED" && job.state !== "RUNNING";
const shareReceipt = v.object({ expires_at: v.string() });

function replyFromPlan(plan: Plan, message: string): Pick<Turn, "text" | "sources"> {
  if (/\b(?:sources?|evidence|citation|policy)\b/i.test(message)) {
    return { text: plan.evidence.length ? "These are the official pages behind this check. The plan includes the specific passages."
      : "This check didn’t retrieve a current official source for this stage. Use Research again to check for one.",
      sources: [...new Map(plan.evidence.map((source) => [source.url, { name: source.institution, url: source.url }])).values()] };
  }
  const document = mentionedDocument(message);
  if (document && /\b(?:submit|accept|instead|only have|can i use|enough)\b/i.test(message)) {
    if (plan.document?.officialName.toLowerCase() === document) {
      return { text: `This plan identifies ${plan.document.officialName} as an option at this stage. Check the requirements and official sources in the plan.` };
    }
    const stage = plan.context.stage === "APPLICATION" ? "application review" : "final verification";
    return { text: `This plan has no verified acceptance rule for ${document} at this stage. Ask ${plan.context.destinationName} whether they can use that document for ${stage}.` };
  }
  const acquisition = /\b(?:how (?:do i|can i) (?:get|request|obtain)|where .*?(?:get|request))\b/i.test(message);
  const step = (acquisition && plan.steps.find((item) => item.id === "discovered-issuer")) || plan.steps[0];
  if (step) {
    return {
      text: `${step.title}\n${step.detail.split("\n\n")[0]}`,
      sources: plan.evidence.filter((source) => step.evidenceIds.includes(source.id))
        .map((source) => ({ name: source.institution, url: source.url })),
    };
  }
  if (plan.primaryAction.url) {
    return { text: plan.scopeSummary, sources: [{ name: "Open the official requirements", url: plan.primaryAction.url }] };
  }
  return { text: `This check found no official instructions that establish what ${plan.context.destinationName} will accept at this stage. Use Research again to look for current sources.` };
}

function saved() {
  const raw = sessionStorage.getItem(storageKey);
  if (!raw) return null;
  try {
    const stored = v.parse(v.object({ session: allowedSession, jobId: v.optional(v.pipe(v.string(), v.uuid())),
      previous: v.optional(v.array(v.pipe(v.string(), v.uuid()))), draft: v.optional(draftSchema) }), JSON.parse(raw));
    const session = v.parse(allowedSession, stored.session);
    if (Date.parse(session.expires_at) > Date.now()) return { ...stored, session };
  } catch { /* discard an invalid tab record */ }
  sessionStorage.removeItem(storageKey);
  return null;
}

function store(session: Session | null, jobId?: string, draft?: Draft) {
  if (!session) { sessionStorage.removeItem(storageKey); return; }
  const current = jobId ? saved() : null;
  const previous = current?.session.token === session.token
    ? [...new Set([...(current.previous ?? []), ...(current.jobId ? [current.jobId] : [])])].filter((id) => id !== jobId)
    : [];
  sessionStorage.setItem(storageKey, JSON.stringify({ session, jobId, draft, previous }));
}

function Picker({ label, value, select, hint }: { label: string; value: Institution | null;
  select: (item: Institution | null) => void; hint?: string }) {
  const id = useId();
  const [query, setQuery] = useState(value?.display_name ?? "");
  const [activated, activate] = useState(false);
  const [options, setOptions] = useState<Institution[]>([]);
  const [status, setStatus] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const text = query.trim();
    if (text.length < 2 || text === value?.display_name) return;
    const controller = new AbortController();
    const key = text.toLowerCase();
    const timer = setTimeout(() => {
      const found = cache.get(key);
      if (found && found.expires > Date.now()) { setOptions(found.list); setStatus(""); return; }
      setStatus("Searching institutions…");
      read(`/v1/institutions?limit=10&q=${encodeURIComponent(text)}`, institutionsSchema, { signal: controller.signal })
        .then((list) => {
          if (controller.signal.aborted) return;
          if (cache.size >= 32) cache.delete(cache.keys().next().value!);
          cache.set(key, { list, expires: Date.now() + 60000 });
          setOptions(list); setStatus(list.length ? "" : "No matching institution.");
        })
        .catch((error) => { if (!controller.signal.aborted) setStatus(describe(error)); });
    }, 180);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [query, retry, value?.display_name]);
  function inputChanged(text: string) {
    setQuery(text);
    setOptions([]);
    setStatus("");
  }
  const placeholder = <input id={id} placeholder={hint ? `Search ${hint}` : "Type an institution name"} maxLength={128}
    role="combobox" aria-expanded="false" aria-autocomplete="list" autoComplete="off"
    value={query || value?.display_name || ""} onFocus={() => { void import("./picker-box"); }}
    onChange={(event) => { if (value) select(null); inputChanged(event.target.value); activate(true); }} />;
  return <div className="field">
    <label htmlFor={id}>{label}</label>
    {activated ? <Suspense fallback={placeholder}>
      <PickerBox id={id} options={options} query={query} value={value} select={select} inputChanged={inputChanged} />
    </Suspense> : placeholder}
    {hint && !value && !query && <button type="button" className="chat-hint" onClick={() => { inputChanged(hint); activate(true); }}>
      Search for {hint}
    </button>}
    {status && <div role="status">{status} {status.includes("Try again") &&
      <button type="button" onClick={() => setRetry((n) => n + 1)}>Retry search</button>}</div>}
  </div>;
}

function token() {
  return btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(32))))
    .replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

export function Journey({ resume = false }: { resume?: boolean }) {
  const [state, dispatch] = useReducer((current: State, event: Event): State =>
    event.job && !current.session && !event.session ? current : { ...current, ...event }, initial);
  const [selectedShare, setSelectedShare] = useState(false);
  const [includeStatus, setIncludeStatus] = useState(false);
  const [shared, setShared] = useState<{ url: string; key: string; expires: string } | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const turnId = useRef(0);
  const [savedPlan, setSavedPlan] = useState(false);
  const [hints, setHints] = useState<{ sourceHint?: string; destinationHint?: string }>({});
  const request = useRef<AbortController | null>(null);
  const retry = useRef<{ body: string; key: string } | null>(null);
  const shareAttempt = useRef<{ job: string; include: boolean; view: string; management: string; id: string } | null>(null);
  const heading = useRef<HTMLDivElement>(null);
  const { draft, session, job, step } = state;
  const previousStep = useRef(step);
  useEffect(() => {
    if (previousStep.current === step) return;
    previousStep.current = step;
    heading.current?.focus({ preventScroll: true });
  }, [step]);

  useEffect(() => {
    const record = saved();
    if (!record) return;
    const controller = new AbortController();
    const verify = async () => {
      try {
        await read("/v1/auth/session", sessionSchema, { token: record.session.token, signal: controller.signal });
        dispatch({ session: record.session });
        setSavedPlan(Boolean(record.jobId));
        if (resume && record.jobId) {
          const result = await (await import("./job-api")).readJob(`/v1/jobs/${encodeURIComponent(record.jobId)}`,
            { token: record.session.token, signal: controller.signal });
          dispatch({ job: result, step: terminal(result) ? "plan" : "working", ...(record.draft && { draft: record.draft }) });
        }
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) store(null);
        dispatch({ error: describe(error) });
      }
    };
    void verify();
    return () => controller.abort();
  }, [resume]);

  const jobId = job?.job_id;
  const bearer = session?.token;
  useEffect(() => {
    if (step !== "working" || !jobId || !bearer) return;
    const controller = new AbortController();
    let after = 0;
    const run = async () => {
      try {
        for (const delay of [0, 500, 1000, 2000, 4000, 8000]) {
          if (controller.signal.aborted) return;
          if (delay) {
            dispatch({ notice: "Reconnecting to your document check…" });
            await new Promise((resolve) => setTimeout(resolve, delay));
          }
          try {
            if (controller.signal.aborted) return;
            const transport = await import("./job-api");
            await transport.watch(jobId, bearer, after, controller.signal, (event) => {
              after = event.seq;
              if (event.type === "accepted") {
                void transport.readJob(`/v1/jobs/${jobId}`, { token: bearer, signal: controller.signal }).then((current) => {
                  if (!controller.signal.aborted && current.state === "RUNNING") dispatch({ job: current });
                }).catch(() => {});
              }
            });
          } catch (error) {
            if (controller.signal.aborted || error instanceof ApiError && [401, 404].includes(error.status)) throw error;
          }
          try {
            const result = await (await import("./job-api")).readJob(`/v1/jobs/${jobId}`, { token: bearer, signal: controller.signal });
            if (controller.signal.aborted) return;
            if (terminal(result)) {
              dispatch({ job: result, step: "plan", notice: "" });
              return;
            }
            after = result.last_event_seq;
          } catch (error) {
            if (controller.signal.aborted || error instanceof ApiError && [401, 404].includes(error.status)) throw error;
          }
        }
        dispatch({ error: "The connection was interrupted. Open your plan to retry." });
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) {
          store(null); dispatch({ session: null, job: null, step: "situation", error: describe(error) });
        } else dispatch({ error: describe(error) });
      }
    };
    void run();
    return () => controller.abort();
  }, [step, jobId, bearer]);

  async function submit(active: Session) {
    if (!draft.source || !draft.destination || !draft.stage || state.busy && step !== "login") return;
    const body: JobInput = { schema_version: 1, source_institution_id: draft.source.id,
      destination_institution_id: draft.destination.id, stage: draft.stage, academic_status: draft.academic };
    const canonical = JSON.stringify(body);
    if (retry.current?.body !== canonical) retry.current = { body: canonical, key: token() };
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    dispatch({ busy: true, error: "" });
    try {
      const result = await (await import("./job-api")).readJob("/v1/jobs", { body, key: retry.current.key, token: active.token, signal: controller.signal });
      if (controller.signal.aborted) return;
      retry.current = null;
      store(active, result.job_id, draft);
      setSavedPlan(true);
      shareAttempt.current = null; setShared(null); setSelectedShare(false); setIncludeStatus(false);
      dispatch({ job: result, step: terminal(result) ? "plan" : "working", busy: false, notice: "" });
    } catch (error) {
      if (!controller.signal.aborted) dispatch({ step: "situation", busy: false, error: describe(error) });
    }
  }

  async function clarify(qualificationLevel: "BACHELOR" | "OTHER" | "UNKNOWN") {
    if (!job || !session || state.busy) return;
    const body = { qualification_level: qualificationLevel };
    const canonical = `${job.job_id}:${qualificationLevel}`;
    if (retry.current?.body !== canonical) retry.current = { body: canonical, key: token() };
    dispatch({ busy: true, error: "" });
    try {
      const result = await (await import("./job-api")).readJob(`/v1/jobs/${job.job_id}/continue`,
        { body, key: retry.current.key, token: session.token });
      store(session, result.job_id, draft);
      shareAttempt.current = null; setShared(null); setSelectedShare(false);
      dispatch({ job: result, step: terminal(result) ? "plan" : "working", busy: false, notice: "" });
    } catch (error) { dispatch({ busy: false, error: describe(error) }); }
  }

  const update = (patch: Partial<Draft>) => dispatch({ draft: { ...draft, ...patch }, error: "" });

  function turn(role: Turn["role"], text: string, sources?: Turn["sources"]) {
    const id = ++turnId.current;
    setTurns((history) => [...history.slice(-31), { id, role, text, sources }]);
  }

  function send(message: string) {
    turn("you", message);
    const parsed = interpretCase(message);
    if (step === "plan" && (parsed.stage || parsed.academic)) {
      update({ stage: parsed.stage ?? draft.stage ?? job?.plan?.context.stage ?? null,
        academic: parsed.academic ?? job?.plan?.context.academicStatus ?? draft.academic });
      dispatch({ step: draft.source && draft.destination ? "situation" : "institutions", notice: "" });
      return;
    }
    if (step === "plan" && job?.plan) {
      const reply = replyFromPlan(job.plan, message);
      turn("assistant", reply.text, reply.sources);
      return;
    }
    setHints({ sourceHint: parsed.sourceHint ?? hints.sourceHint, destinationHint: parsed.destinationHint ?? hints.destinationHint });
    update({ stage: parsed.stage ?? draft.stage, academic: parsed.academic ?? draft.academic });
    dispatch({ step: draft.source && draft.destination ? "situation" : "institutions", notice: "" });
  }

  const clear = async () => {
    if (!job || !session) return;
    dispatch({ busy: true, error: "" });
    try {
      const previous = saved()?.previous ?? [];
      for (const id of [...previous, job.job_id]) {
        try { await api(`/v1/jobs/${id}`, { method: "DELETE", token: session.token }); }
        catch (error) { if (!(error instanceof ApiError && error.status === 404)) throw error; }
      }
      store(session); retry.current = null; shareAttempt.current = null; setShared(null); setSelectedShare(false);
      setSavedPlan(false); setTurns([]); setHints({});
      dispatch({ ...initial, session, notice: "Your plan was cleared and its links were revoked." });
    } catch { dispatch({ busy: false, deviceClear: true, error: "Could not confirm deletion. Your plan is still available here. Try again." }); }
  };

  return <ChatFrame open={step !== "intake"} busy={state.busy || step === "working" || step === "login"}
    turns={turns} onSend={send} hasSavedPlan={savedPlan} notice={state.notice} error={state.error}
    onGuided={() => dispatch({ step: "institutions", notice: "", error: "" })}>
    <article className="flow chat-reply">
    <div ref={heading} tabIndex={-1}>
      {step === "institutions" && <><h1>Which institutions are involved?</h1><p className="muted">Confirm who issued your academic records and where you’re sending them.</p></>}
      {step === "situation" && <h1>Confirm your situation</h1>}
      {step === "login" && <h1>Sign in to run the check</h1>}
      {step === "working" && <h1>Checking your document options</h1>}
      {step === "plan" && (job?.plan?.clarification ? <h1>Was your previous degree a bachelor’s?</h1> : job?.plan
        ? <Suspense fallback={<h1>Loading your plan</h1>}><Result plan={job.plan} /></Suspense>
        : <h1>{job?.state === "CANCELED" ? "Document check canceled" : "This check did not finish"}</h1>)}
    </div>
    {step === "institutions" && <div className="stack">
      <Picker label="Degree-awarding institution" value={draft.source} hint={hints.sourceHint} select={(source) => update({ source })} />
      <Picker label="Destination institution" value={draft.destination} hint={hints.destinationHint} select={(destination) => update({ destination })} />
      <div className="actions"><button className="primary" disabled={!draft.source || !draft.destination}
        onClick={() => dispatch({ step: "situation", error: "", notice: "" })}>Continue</button>
      {resume ? <a href="/">Start a new check</a> : session && <a href="/plan">Open saved plan</a>}</div>
    </div>}
    {step === "situation" && <form className="stack" onSubmit={(event) => {
      event.preventDefault();
      if (session && Date.parse(session.expires_at) > Date.now()) void submit(session);
      else dispatch({ step: "login", error: "" });
    }}>
      <p className="muted">{draft.source?.display_name} → {draft.destination?.display_name}</p>
      <label className="field">Application stage<select required value={draft.stage ?? ""} onChange={(event) => update({ stage: (event.target.value || null) as Draft["stage"] })}>
        <option value="" disabled>Choose a stage</option>
        {Object.entries(stageLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label className="field">Academic status<select value={draft.academic} onChange={(event) => update({ academic: event.target.value as Draft["academic"] })}>
        {Object.entries(statusLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <p className="muted">Your choices are used to prepare this plan. <a href="/privacy">Privacy choices</a></p>
      <div className="actions"><button type="button" onClick={() => dispatch({ step: "institutions", error: "" })}>Back</button>
      <button className="primary" disabled={state.busy}>Check document options</button></div>
    </form>}
    {step === "login" && <form className="stack" onSubmit={async (event) => {
      event.preventDefault(); const form = event.currentTarget; const data = new FormData(form);
      dispatch({ busy: true, error: "" });
      try {
        const active = await read("/v1/auth/login", loginSchema, { body: { username: data.get("username"), password: data.get("password") } });
        form.reset(); store(active); dispatch({ session: active }); await submit(active);
      } catch (error) { dispatch({ busy: false, error: describe(error) }); }
    }}>
      <p className="muted">Sign in with your test credentials to run the document check. <a href="/example">View an example</a></p>
      <label className="field">Username<input name="username" defaultValue="testuser" autoComplete="username" required maxLength={64} /></label>
      <label className="field">Passphrase<input name="password" type="password" autoComplete="current-password" required maxLength={256} /></label>
      <div className="actions"><button type="button" onClick={() => dispatch({ step: "situation", error: "" })}>Back</button>
      <button className="primary" disabled={state.busy}>Sign in and check</button></div>
    </form>}
    {step === "working" && <><p role="status">{job?.state === "QUEUED" ? "Your check is in the queue." : "Checking the available official evidence."}</p>
      {draft.source && draft.destination && <p className="muted">{draft.source.display_name} → {draft.destination.display_name}</p>}
      <div className="actions"><button onClick={async () => {
        if (!session || !job) return;
        try {
          const result = await (await import("./job-api")).readJob(`/v1/jobs/${job.job_id}/cancel`, { body: {}, token: session.token });
          dispatch({ job: result, step: "plan" });
        } catch (error) { dispatch({ error: describe(error) }); }
      }}>Cancel check</button><a href="/plan">Reopen plan</a></div></>}
    {step === "plan" && job && session && <div className="stack">
      {job.plan?.outcome === "ASK_ADMISSIONS" && !job.plan.clarification && <details className="panel">
        <summary>Draft a question for the receiving program</summary>
        <p>{job.plan.context.stage === "APPLICATION"
          ? `I’m applying with academic records from ${job.plan.context.sourceName}. Which record can I submit for application review, and when would you need the final official documents?`
          : `I’m completing enrollment with academic records from ${job.plan.context.sourceName}. Which documents show the required degree conferral, who should send them, and what is the deadline?`}</p>
      </details>}
      {job.plan?.clarification && <div className="actions">
        <button className="primary" disabled={state.busy} onClick={() => void clarify("BACHELOR")}>Yes, a bachelor’s</button>
        <button disabled={state.busy} onClick={() => void clarify("OTHER")}>A different degree</button>
        <button disabled={state.busy} onClick={() => void clarify("UNKNOWN")}>Not sure</button>
      </div>}
      <div className="actions">
      {job.plan && <><button onClick={() => setSelectedShare(!selectedShare)}>Share plan</button>
      <button onClick={async () => {
        const plan = job.plan;
        if (!plan) return;
        const text = [`${plan.context.sourceName} → ${plan.context.destinationName}`, plan.scopeSummary,
          ...plan.materialConditions.map((item) => item.text),
          ...plan.steps.map((item, index) => `${index + 1}. ${item.title}\n${item.detail}`),
          ...new Set(plan.evidence.flatMap((item) => safeLink(item.url) ?? []))].join("\n\n");
        try {
          await navigator.clipboard.writeText(text);
          dispatch({ notice: "Plan copied." });
        } catch { dispatch({ error: "Could not access the clipboard. You can export the plan instead." }); }
      }}>Copy plan</button>
      <button onClick={async () => {
        try {
          const response = await api(`/v1/jobs/${job.job_id}/export`, { token: session.token });
          const url = URL.createObjectURL(await response.blob());
          const anchor = document.createElement("a"); anchor.href = url; anchor.download = "credevia-plan.json"; anchor.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch (error) { dispatch({ error: describe(error) }); }
      }}>Export JSON</button></>}
      <button disabled={state.busy} onClick={clear}>Clear my plan</button>
      {draft.source && draft.destination && draft.stage && !job.plan?.clarification &&
        <button disabled={state.busy} onClick={() => void submit(session)}>Research again</button>}
      {!job.plan?.clarification && <button disabled={state.busy} onClick={() => {
        dispatch({ step: draft.source && draft.destination ? "situation" : "institutions", error: "", notice: "" });
      }}>Edit case</button>}
      {state.deviceClear && <button onClick={() => {
        store(null); retry.current = null; shareAttempt.current = null; setShared(null); setSelectedShare(false);
        setSavedPlan(false); setTurns([]); setHints({});
        dispatch({ ...initial, notice: "Cleared on this device. The server plan and any links may still be available." });
      }}>Clear on this device</button>}
      </div>
      {selectedShare && job.plan && <section className="panel" aria-label="Share preview">
        <h2>Share preview</h2>
        <p>Anyone with the link can see the preview below for up to 30 days.</p>
        <label><input type="checkbox" checked={includeStatus} onChange={(event) => setIncludeStatus(event.target.checked)} /> Include academic status</label>
        {includeStatus && <p>Academic status: {job.plan.context.academicStatus?.toLowerCase().replaceAll("_", " ")}</p>}
        <Suspense fallback={<p role="status">Loading preview…</p>}><Result plan={job.plan} headingLevel={3} /></Suspense>
        <button disabled={state.busy} onClick={async () => {
          dispatch({ busy: true, error: "" });
          try {
            if (shareAttempt.current?.job !== job.job_id || shareAttempt.current?.include !== includeStatus) {
              shareAttempt.current = { job: job.job_id, include: includeStatus, view: token(), management: token(), id: token() };
            }
            const attempt = shareAttempt.current;
            const receipt = await read(`/v1/jobs/${job.job_id}/share`, shareReceipt, {
              body: { view_token: attempt.view, management_token: attempt.management, include_status: includeStatus },
              key: attempt.id, token: session.token,
            });
            setShared({ url: `${location.origin}/p/${attempt.view}`, key: attempt.management, expires: receipt.expires_at });
          } catch (error) { dispatch({ error: describe(error) }); }
          finally { dispatch({ busy: false }); }
        }}>Create link</button>
        {shared && <div className="stack">
          <label className="field">Public link<input readOnly value={shared.url} /></label>
          <button onClick={() => void navigator.clipboard.writeText(shared.url).then(() => dispatch({ notice: "Link copied." })).catch(() => dispatch({ error: "Select the public link to copy it." }))}>Copy link</button>
          <label className="field">Separate management key<input readOnly value={shared.key} /></label>
          <p className="muted">Save this key separately to revoke the link from its shared page. Expires {shared.expires.slice(0, 10)}.</p>
          <button onClick={async () => {
            try {
              await api(`/v1/plans/${shared.url.split("/").pop()}`, { method: "DELETE", token: shared.key });
              setShared(null); shareAttempt.current = null; dispatch({ notice: "Share revoked." });
            } catch (error) { dispatch({ error: describe(error) }); }
          }}>Revoke link</button>
        </div>}
      </section>}
    </div>}
    {session && <p><button onClick={async () => {
      try {
        await api("/v1/auth/logout", { body: {}, token: session.token });
        store(null); retry.current = null; shareAttempt.current = null; setShared(null); setSelectedShare(false); dispatch(initial);
        setSavedPlan(false); setTurns([]); setHints({});
      } catch (error) { dispatch({ error: describe(error) }); }
    }}>Sign out</button></p>}
    </article>
  </ChatFrame>;
}

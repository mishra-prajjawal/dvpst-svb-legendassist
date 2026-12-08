"use client";

import { useEffect, useState } from "react";
import { api, read } from "../../api";
import { planSchema, type Plan } from "../../job-api";
import { Result } from "../../result";

export function Shared({ id }: { id: string }) {
  const [result, setResult] = useState<Plan | "missing" | null>(null);
  const [key, setKey] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => {
    const abort = new AbortController();
    read(`/v1/plans/${encodeURIComponent(id)}`, planSchema, { signal: abort.signal })
      .then(setResult).catch(() => { if (!abort.signal.aborted) setResult("missing"); });
    return () => abort.abort();
  }, [id]);
  return <article className="flow">
    {result === "missing" ? <><h1>This shared plan is unavailable</h1><a href="/example">View an example</a></>
      : result ? <><p className="muted">Shared document plan</p>{result.context.academicStatus && <p>Academic status: {result.context.academicStatus.toLowerCase().replaceAll("_", " ")}</p>}<Result plan={result} /></>
      : <h1>Opening the shared plan…</h1>}
    {result && result !== "missing" && <details><summary>Manage this share</summary>
      <form className="stack" onSubmit={async (event) => {
        event.preventDefault();
        try {
          await api(`/v1/plans/${encodeURIComponent(id)}`, { method: "DELETE", token: key });
          setResult("missing"); setKey("");
        } catch { setMessage("Could not revoke this share. Check your management key and try again."); }
      }}>
        <label className="field">Management key<input type="password" required autoComplete="off" value={key}
          onChange={(event) => setKey(event.target.value)} /></label>
        <div><button>Stop sharing</button></div><p role="status">{message}</p>
      </form></details>}
  </article>;
}

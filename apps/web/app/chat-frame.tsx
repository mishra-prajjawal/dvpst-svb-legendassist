"use client";

import { MessageScroller } from "@shadcn/react/message-scroller";
import { useRef, useState, type ReactNode } from "react";
import { safeLink } from "./api";

export const prompts = [
  ["Applying before graduation", "I’m in my final year at IIT Bombay and applying to Stanford. My degree certificate won’t be ready in time."],
  ["Waiting for results", "I’ve finished my final exams, but my results are still pending. What can I submit for my application?"],
] as const;

export type Turn = { id: number; role: "you" | "assistant"; text: string; sources?: { name: string; url: string }[] };

export function ChatFrame({ open, busy, hasSavedPlan, turns, onSend, onGuided, notice, error, children }: {
  open: boolean;
  busy: boolean;
  hasSavedPlan: boolean;
  turns: Turn[];
  onSend: (message: string) => void;
  onGuided: () => void;
  notice: string;
  error: string;
  children: ReactNode;
}) {
  const [message, setMessage] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  const submit = () => {
    const text = message.trim();
    if (!text || busy) return;
    onSend(text);
    setMessage("");
  };

  return <div className="case-chat">
    <aside className="chat-sidebar" aria-label="Case navigation">
      <a className="chat-brand" href="/" aria-label="Credevia home">
        <span className="chat-emblem" aria-hidden="true">C</span><span>credevia</span>
      </a>
      <nav aria-label="Your cases">
        <a className="chat-new" href="/"><span aria-hidden="true">+</span> New case</a>
        {hasSavedPlan && <a href="/plan">Saved plan</a>}
        <a href="/example#unclear">Replay an example</a>
      </nav>
      <a className="chat-privacy" href="/privacy">Privacy choices</a>
    </aside>
    <div className="chat-body">
      <header className="chat-header">
        <a className="chat-mobile-brand" href="/" aria-label="Credevia home">
          <span className="chat-emblem" aria-hidden="true">C</span>
        </a>
        <span>Document check</span>
        <a className="chat-header-link" href="/example#unclear">View replay <span aria-hidden="true">↗</span></a>
      </header>
      <MessageScroller.Provider autoScroll scrollMargin={16}>
        <MessageScroller.Root className="chat-scroll">
          <MessageScroller.Viewport className="chat-viewport" role="region" aria-label="Conversation" tabIndex={0}>
            <MessageScroller.Content className={open ? "chat-thread" : "chat-thread chat-thread-empty"}>
              {!open && <div className="chat-welcome">
                <span aria-hidden="true" className="chat-welcome-mark">C</span>
                <h1>What are you trying to get done?</h1>
                <p>Describe the document you need and where you are in the process.</p>
                <div className="chat-prompts">
                  {prompts.map(([label, text]) => <button key={label} type="button" onClick={() => {
                    setMessage(text);
                    field.current?.focus();
                  }}>{label}<span aria-hidden="true">↗</span></button>)}
                </div>
                <button className="chat-guided" type="button" onClick={onGuided}>Choose institutions</button>
                {hasSavedPlan && <a href="/plan">Open saved plan</a>}
              </div>}
              {turns.map((turn) => <MessageScroller.Item key={turn.id} messageId={String(turn.id)}
                scrollAnchor={turn.role === "you"} className={turn.role === "you" ? "chat-turn chat-turn-you" : "chat-turn"}>
                <span className="chat-author">{turn.role === "you" ? "You" : "Credevia"}</span>
                <p className="chat-text">{turn.text}</p>
                {turn.sources?.map((source) => {
                  const url = safeLink(source.url);
                  return url && <a className="chat-source" key={url} href={url} rel="noreferrer">{source.name}</a>;
                })}
              </MessageScroller.Item>)}
              {open && <MessageScroller.Item messageId="current" className="chat-turn chat-current">
                <span className="chat-author">Credevia</span>
                {children}
              </MessageScroller.Item>}
            </MessageScroller.Content>
          </MessageScroller.Viewport>
          <MessageScroller.Button direction="end" behavior="auto" className="chat-jump" aria-label="Jump to latest message">
            <span aria-hidden="true">↓</span>
          </MessageScroller.Button>
        </MessageScroller.Root>
      </MessageScroller.Provider>
      <div className="chat-dock">
        {error && <p className="chat-feedback error" role="alert">{error}</p>}
        {notice && <p className="chat-feedback" role="status">{notice}</p>}
        <form className="chat-composer" onSubmit={(event) => { event.preventDefault(); submit(); }}>
          <label className="visually-hidden" htmlFor="case-message">{open ? "Ask a follow-up" : "Describe your situation"}</label>
          <textarea id="case-message" ref={field} value={message} maxLength={600} rows={2} autoComplete="off"
            onChange={(event) => setMessage(event.target.value)} placeholder={open ? "Ask a follow-up or tell us what changed…" : "Describe your academic document problem…"}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                submit();
              }
            }} />
          <button className="chat-send" type="submit" disabled={busy || !message.trim()} aria-label="Send message">
            <span aria-hidden="true">↑</span>
          </button>
        </form>
        <p className="chat-dock-note">Use general details. Keep student IDs and document contents out of the chat. <a href="/privacy">Privacy</a></p>
      </div>
    </div>
  </div>;
}

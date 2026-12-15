<script lang="ts">
  import { getContext, tick, onDestroy, onMount } from "svelte";
  import { post, type State, type Meal } from "./api";
  import Button from "./button.svelte";
  import Input from "./input.svelte";
  import Sparkles from "@lucide/svelte/icons/sparkles";
  import X from "@lucide/svelte/icons/x";
  import Send from "@lucide/svelte/icons/arrow-up";
  import Down from "@lucide/svelte/icons/arrow-down";
  import Copy from "@lucide/svelte/icons/copy";
  import Retry from "@lucide/svelte/icons/rotate-ccw";
  import Edit from "@lucide/svelte/icons/pencil";
  import Up from "@lucide/svelte/icons/thumbs-up";
  import Bad from "@lucide/svelte/icons/thumbs-down";
  import Book from "@lucide/svelte/icons/book-open";
  import Clock from "@lucide/svelte/icons/clock-3";
  import Soup from "@lucide/svelte/icons/soup";
  import Check from "@lucide/svelte/icons/check";
  let {
    s,
    jump,
    refresh,
  }: { s: State; jump: (tab: string, id?: number) => void; refresh: () => Promise<void> } =
    $props();
  type Turn = { q: string; text: string; ids: number[]; intent: string; vote?: number };
  type Draft = { title: string; qty: string; address: string; expires: string };
  type Review = { kind: string; approval: string; draft: Draft };
  let ngo = $derived(s.me?.role === "NGO"),
    prompts = $derived(
      ngo
        ? ["Find a pickup", "My claims", "Pickup history", "Choose capacity"]
        : ["Donate food", "Repeat my last donation", "My listings", "Donation history", "My impact"]
    );
  let dialog: HTMLDialogElement,
    box: HTMLDivElement,
    input: HTMLTextAreaElement,
    controller: AbortController | undefined;
  let turns = $state<Turn[]>([]),
    text = $state(""),
    busy = $state(false),
    draft = $state<Draft>(),
    review = $state<Review>(),
    issue = $state(""),
    capacity = $state<number>(),
    follow = $state(true),
    copied = $state(-1),
    height = $state(0);
  const blank = () => ({ title: "", qty: "", address: s.me?.address || "", expires: "" });
  const date = (v: string) => new Date(+v).toLocaleString();
  function local(v: string) {
    if (!v) return "";
    const d = new Date(+v);
    return new Date(+d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }
  function tab(m: Meal) {
    return m.collected ? (ngo ? "2" : "1") : ngo && m.ngo ? "1" : "0";
  }
  function view(m: Meal) {
    dialog.close();
    jump(tab(m), m.id);
  }
  function end(force = false) {
    tick().then(() => {
      if (box && (force || follow)) box.scrollTop = box.scrollHeight;
    });
  }
  const memory =
    getContext<Map<string, { turns: Turn[]; draft?: Draft; review?: Review; text: string }>>(
      "assistant"
    );
  onMount(() => {
    const key = [s.sim, s.me?.id, s.csrf].join("-");
    const saved = memory.get(key);
    memory.clear();
    if (saved) {
      turns = saved.turns;
      draft = saved.draft;
      review = saved.review;
      text = saved.text;
    }

    const vv = window.visualViewport;
    const resize = () => {
      height = vv?.height || innerHeight;
    };
    resize();
    vv?.addEventListener("resize", resize);
    return () => {
      vv?.removeEventListener("resize", resize);
      memory.set(key, { turns, draft, review, text });
    };
  });
  onDestroy(() => controller?.abort());
  async function ask(q: string) {
    q = q.trim();
    if (!q || busy || review) return;
    text = "";
    issue = "";
    busy = true;
    follow = true;
    turns = [...turns.slice(-15), { q, text: "", intent: "", ids: [] }];
    const t = turns[turns.length - 1];
    await tick();
    box
      .querySelectorAll(".bubble")
      .item(box.querySelectorAll(".bubble").length - 1)
      ?.scrollIntoView({ block: "start" });
    end(true);
    const repeat = /repeat|same as last/i.test(q);
    let intent = /history|past donations/i.test(q)
      ? "history"
      : /impact/i.test(q)
        ? "impact"
        : ngo
          ? /capacity/i.test(q)
            ? "capacity"
            : /claims|collect|picked up/i.test(q)
              ? "claims"
              : "available"
          : repeat || /donate|post|share|servings?|kg|packets?/i.test(q)
            ? "post"
            : "listings";
    let sourceIds: number[] | undefined;
    let food = { title: "", qty: "" };
    try {
      if (s.chat && !prompts.includes(q) && !repeat) {
        controller = new AbortController();
        const r = await fetch("/api/v1/chat", {
          method: "POST",
          signal: controller.signal,
          headers: { "content-type": "application/json", "x-csrftoken": s.csrf },
          body: JSON.stringify({ message: q, capacity: String(capacity || 0) }),
        });
        if (!r.ok) throw Error("Assistant unavailable. Try a shortcut below.");
        if (r.headers.has("x-records")) sourceIds = JSON.parse(r.headers.get("x-records")!);
        intent = r.headers.get("x-intent") || "help";
        if (r.headers.has("x-food"))
          food = JSON.parse(decodeURIComponent(r.headers.get("x-food")!));
        const reader = r.body!.pipeThrough(new TextDecoderStream()).getReader();
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          t.text += value;
          end();
        }
      }
      t.intent = intent;
      if (intent === "impact") {
        t.text =
          "Your impact score is " +
          (s.leaders.find((l) => l.name === s.me?.name)?.score || 0) +
          " points.";
        return;
      }
      if (intent === "capacity") {
        t.text = "How many servings can you collect?";
        return;
      }
      if (intent === "post" && !ngo) {
        const last = repeat ? s.meals[0] : undefined;
        const match = q.match(/(\d+)\s*(servings?|kg|packets?|portions?|meals?)\b/i);
        draft = {
          ...blank(),
          title:
            last?.title ||
            food.title ||
            (match
              ? q
                  .replace(match[0], "")
                  .trim()
                  .replace(/^(of |donate |post )/i, "")
                  .trim()
              : ""),
          qty: last?.qty || food.qty || (match ? match[1] + " " + match[2] : ""),
        };
        t.text ||= "Check the details and choose a best-before time.";
        return;
      }
      if (["other", "help"].includes(intent)) return;
      let list = s.meals.filter((m) =>
        intent === "history"
          ? m.collected
          : intent === "claims"
            ? m.ngo && !m.collected
            : ngo
              ? !m.ngo &&
                m.expires > Date.now() &&
                (!capacity ||
                  (/^\d+ *(servings?|meals?|portions?)?$/i.test(m.qty) &&
                    parseInt(m.qty) <= capacity))
              : !m.collected
      );
      if (ngo && intent !== "history") list.sort((a, b) => a.expires - b.expires);
      t.ids = sourceIds ?? list.slice(0, 3).map((m) => m.id);
      t.text ||= list.length ? "Here are your matches." : "No matching listings right now.";
    } catch (e) {
      t.text ||= "I couldn't connect. Try again or choose a shortcut.";
    } finally {
      busy = false;
      end();
    }
  }
  async function prepare(kind: string, id = 0) {
    if (busy || review) return;
    busy = true;
    issue = "";
    try {
      review = await post("approval", s.csrf, {
        kind,
        id: String(id),
        ...(kind === "post" ? draft : {}),
      });
      draft = undefined;
    } catch (e) {
      issue = (e as Error).message;
    } finally {
      busy = false;
      end(true);
    }
  }
  async function decide(answer: string) {
    if (!review || busy) return;
    busy = true;
    issue = "";
    const a = review;
    try {
      const r = await post("approval", s.csrf, { approval: a.approval, answer });
      review = undefined;
      if (answer === "edit") {
        draft = a.draft;
        return;
      }
      if (r.id) await refresh();
      turns.push({
        q: "",
        text: r.cancelled
          ? "Cancelled. Nothing changed."
          : a.kind === "post"
            ? "Donation published."
            : a.kind === "claim"
              ? "Pickup claimed."
              : "Collection recorded.",
        intent: r.cancelled ? "cancel" : a.kind + "-done",
        ids: r.id ? [r.id] : [],
      });
    } catch (e) {
      issue = (e as Error).message;
      review = undefined;
      await refresh();
    } finally {
      busy = false;
      end(true);
    }
  }
</script>

<button
  type="button"
  class="orb"
  aria-label="Open FoodConnect assistant"
  onclick={() => {
    dialog.showModal();
    end(true);
  }}
>
  <Sparkles />
</button>
<dialog
  bind:this={dialog}
  aria-label="FoodConnect assistant"
  class="messenger"
  style:--vh={height + "px"}
>
  <div class="top">
    <span class="avatar"><Sparkles /></span>
    <div>
      <b>FoodConnect</b><small>
        {s.chat ? "AI assistant" : "Food guide"}{s.sim ? " · Simulation" : ""}
      </small>
    </div>
    <button type="button" aria-label="Close assistant" onclick={() => dialog.close()}><X /></button>
  </div>
  <div
    class="thread"
    bind:this={box}
    onscroll={() => (follow = box.scrollHeight - box.scrollTop - box.clientHeight < 48)}
  >
    {#if !turns.length}<div class="welcome">
        <h2>Hi, {s.me?.name}</h2>
        <p>{ngo ? "Looking for food to collect?" : "What would you like to share?"}</p>
      </div>{/if}
    {#each turns as t, i}
      {#if t.q}<div class="bubble">
          {t.q}<button
            title="Edit"
            aria-label="Edit"
            onclick={() => {
              text = t.q;
              input.focus();
            }}
          >
            <Edit />
          </button>
        </div>{/if}
      <div class="reply">
        {#each t.text.split("**") as part, j}{#if j % 2}<b>
              {part}
            </b>{:else}{part}{/if}{/each}{#if !t.text && busy}Thinking…{/if}
      </div>
      {#each t.ids as id}
        {@const m = s.meals.find((m) => m.id === id)}
        {#if m}<div class="result">
            <b><Soup /> {m.title}</b><small>{m.qty} · {m.author}</small><small>
              <Clock />
              {new Date(m.collected || m.expires).toLocaleString()}
            </small>
            <div class="actions">
              <button class="link" onclick={() => view(m)}>View listing ↗</button>
              {#if ngo && !m.collected}<Button
                  size="sm"
                  disabled={busy || !!review}
                  onclick={() => prepare(m.ngo ? "collect" : "claim", id)}
                >
                  {m.ngo ? "Mark collected" : "Claim"}
                </Button>{:else if ngo && m.feedback === null}<a
                  class="link"
                  href={"/donations/feedback/" + id + "/"}
                >
                  Give feedback
                </a>{/if}
            </div>
          </div>
        {:else}<small>This listing has changed.</small>{/if}
      {/each}
      {#if t.ids.length}<details>
          <summary>
            <Book /> Used {t.ids.length}
            {t.ids.length === 1 ? "source" : "sources"}
          </summary>
          {#each t.ids as id}{@const m = s.meals.find((m) => m.id === id)}{#if m}<a
                target="_blank"
                rel="noreferrer"
                href={"?tab=" + tab(m) + "&meal=" + id}
              >
                {m.title} · {m.qty} ↗<span class="sr-only">opens in new tab</span>
              </a>{/if}{/each}
        </details>{/if}
      {#if t.intent === "impact"}<a class="link" href="/analytics/report/">View impact ↗</a>{/if}
      {#if t.intent === "capacity" && i === turns.length - 1}<Input
          type="number"
          min="1"
          aria-label="Serving capacity"
          bind:value={capacity}
        /><Button onclick={() => ask("Find a pickup")}>Find matches</Button>{/if}
      {#if t.q && t.text}<div class="toolsline">
          <button
            title="Copy"
            aria-label="Copy"
            onclick={async () => {
              await navigator.clipboard.writeText(t.text);
              copied = i;
              setTimeout(() => (copied = -1), 2000);
            }}
          >
            {#if copied === i}<Check />{:else}<Copy />{/if}
          </button>
          {#each [1, -1] as v}<button
              title={v === 1 ? "Good response" : "Bad response"}
              aria-label={v === 1 ? "Good response" : "Bad response"}
              aria-pressed={t.vote === v}
              onclick={() => (t.vote = t.vote === v ? 0 : v)}
            >
              {#if v === 1}<Up />{:else}<Bad />{/if}
            </button>{/each}
          <button aria-label="Retry" title="Retry" onclick={() => ask(t.q)}><Retry /></button>
        </div>{/if}
    {/each}
    {#if draft}
      <form
        class="result"
        onsubmit={(e) => {
          e.preventDefault();
          prepare("post");
        }}
      >
        <label>Food<Input required bind:value={draft.title} /></label>
        <label>Quantity<Input required bind:value={draft.qty} placeholder="20 servings" /></label>
        <label>Pickup address<Input required bind:value={draft.address} /></label>
        <label>
          Best before<Input
            type="datetime-local"
            required
            min={local(String(Date.now()))}
            value={local(draft.expires)}
            onchange={(e) => {
              if (draft)
                draft.expires = e.currentTarget.value
                  ? String(Date.parse(e.currentTarget.value))
                  : "";
            }}
          />
        </label>
        <div class="actions">
          {#each [30, 60, 120] as offset}
            <Button
              size="sm"
              variant="outline"
              onclick={() => {
                if (draft) draft.expires = String(Math.floor(Date.now() / 60000 + offset) * 60000);
              }}
            >
              +{offset} min
            </Button>
          {/each}
        </div>
        <Button type="submit" disabled={busy || !(+draft.expires > Date.now())}>
          Review donation
        </Button>
      </form>
    {/if}
    {#if review}<div class="result">
        <b>
          {review.kind === "post"
            ? "Publish donation"
            : review.kind === "claim"
              ? "Claim pickup"
              : "Confirm collection"}?
        </b>
        {#if review.kind === "post"}<small>Posting as {s.me?.name}</small>{/if}
        <p>{review.draft.title} · {review.draft.qty}</p>
        <p>{review.draft.address}</p>
        <small>Best before · {date(review.draft.expires)}</small>
        <div class="actions">
          <Button disabled={busy} onclick={() => decide("yes")}>Yes</Button><Button
            variant="outline"
            disabled={busy}
            onclick={() => decide("no")}
          >
            No
          </Button>{#if review.kind === "post"}<button class="link" onclick={() => decide("edit")}>
              Edit
            </button>{/if}
        </div>
      </div>{/if}
    {#if issue}<p role="alert">{issue}</p>{/if}
  </div>
  {#if !follow}<button class="latest" aria-label="Latest message" onclick={() => end(true)}>
      <Down />
    </button>{/if}
  <div class="dock">
    <div class="suggestions">
      {#each prompts as q}<Button
          variant="outline"
          size="sm"
          disabled={busy || !!review}
          onclick={() => ask(q)}
        >
          {q}
        </Button>{/each}
    </div>
    <form
      class="composer"
      onsubmit={(e) => {
        e.preventDefault();
        ask(text);
      }}
    >
      <textarea
        bind:this={input}
        rows="1"
        bind:value={text}
        maxlength="1000"
        placeholder="Ask FoodConnect…"
        aria-label="Ask FoodConnect"
        onkeydown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
            e.preventDefault();
            ask(text);
          }
        }}></textarea><Button
        type="submit"
        aria-label="Send message"
        disabled={busy || !!review || !text.trim()}
      >
        <Send />
      </Button>
    </form>
    {#if s.chat}<small>OpenAI stores messages. Omit personal details.</small>{/if}
  </div>
</dialog>

<style>
  .result :global(.cn-button-variant-outline) {
    color: #085239;
    background: #eff6f2;
    border: 1px solid #dce8e0;
    padding: 8px 10px;
  }
  .messenger:not([open]) {
    display: none;
  }
  .messenger {
    position: fixed;
    inset: auto 22px 22px auto;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 0;
    width: min(406px, 94vw);
    height: min(680px, 90dvh);
    max-height: none;
    max-width: none;
    overflow: hidden;
    border: 1px solid #163d2a17;
    border-radius: 26px;
    background: white;
    box-shadow: 0 18px 70px #09271c35;
  }
  .messenger::backdrop {
    background: #10271e12;
    backdrop-filter: none;
  }
  .top,
  .composer,
  .toolsline,
  .suggestions,
  .bubble {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .top {
    padding: 16px 18px;
    background: linear-gradient(130deg, #e1f6ec, #f7faf9);
    border-bottom: 1px solid #deebe5;
  }
  .avatar,
  .top button,
  .latest {
    display: grid;
    place-items: center;
    width: 42px;
    height: 42px;
    border-radius: 50%;
    background: white;
    color: var(--green);
  }
  .avatar {
    color: white;
    background: var(--green);
    font-size: 19px;
  }
  .top button {
    margin-left: auto;
    color: #23342f;
  }
  .thread {
    overflow-y: auto;
    overscroll-behavior: contain;
    flex: 1;
    padding: 18px;
    overflow-wrap: anywhere;
    font-size: 15px;
  }
  .welcome {
    margin: 40px 0 25px;
  }
  .welcome h2 {
    font-size: 28px;
    margin-bottom: 8px;
  }
  .bubble {
    margin: 16px 0 16px auto;
    width: fit-content;
    max-width: 88%;
    padding: 11px 15px;
    background: #e8f4ed;
    border-radius: 20px 20px 5px 20px;
  }
  .bubble button {
    font-size: 12px;
  }
  .reply {
    white-space: pre-wrap;
    line-height: 1.55;
  }
  .result {
    display: grid;
    gap: 8px;
    margin: 12px 0;
    padding: 14px;
    border: 1px solid #dbe7e1;
    border-radius: 18px;
    box-shadow: 0 4px 10px #09372006;
  }
  .result label {
    display: grid;
    gap: 4px;
    min-width: 0;
  }
  .result .actions {
    justify-content: space-between;
  }
  details,
  .toolsline {
    font-size: 13px;
    color: #50645b;
    margin-top: 10px;
  }
  details a {
    display: block;
    padding: 5px 0;
  }
  .toolsline button {
    width: 30px;
    height: 32px;
  }
  button[aria-pressed="true"] {
    background: #d1eddb;
    color: #075539;
    border-radius: 10px;
  }
  .latest {
    position: absolute;
    bottom: 158px;
    right: 16px;
    box-shadow: 0 2px 14px #102e2420;
  }
  .dock {
    padding: 8px 14px max(12px, env(safe-area-inset-bottom));
    background: white;
  }
  .dock small {
    font-size: 11px;
    text-align: center;
    margin-top: 6px;
  }
  .suggestions {
    overflow: auto;
    scrollbar-width: none;
    padding: 4px 0 10px;
    gap: 7px;
    overscroll-behavior-x: contain;
  }
  .suggestions :global(button) {
    border: 1px solid #dce6df;
    background: white;
    color: #15523c;
    font-size: 13px;
    border-radius: 22px;
    min-height: 38px;
    padding: 7px 13px;
    flex: none;
  }
  .composer {
    border: 1px solid #c9d6d0;
    border-radius: 22px;
    padding: 8px;
    background: #fafbfa;
  }
  .composer:focus-within {
    box-shadow: 0 0 0 3px #00683f19;
    border-color: var(--green);
  }
  textarea {
    field-sizing: content;
    min-height: 28px;
    max-height: 110px;
    resize: none;
    flex: 1;
    padding: 2px 8px;
    outline: none;
    font-size: 16px;
    min-width: 0;
  }
  .composer :global(button) {
    padding: 0;
    width: 40px;
    height: 40px;
    min-height: 40px;
    border-radius: 50%;
  }
  @media (max-width: 700px) {
    .messenger {
      inset: 0;
      width: 100vw;
      height: var(--vh, 100dvh);
      border: 0;
      border-radius: 0;
    }
    .top {
      padding-top: max(14px, env(safe-area-inset-top));
    }
  }
  @media (prefers-reduced-motion: no-preference) {
    .messenger[open] {
      animation: arrive 0.22s ease-out;
    }
    @keyframes arrive {
      from {
        opacity: 0;
        transform: translateY(12px);
      }
    }
  }
</style>

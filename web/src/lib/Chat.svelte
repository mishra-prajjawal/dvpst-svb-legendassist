<script lang="ts">
  let markdown = $state.raw<Promise<typeof import("svelte-streamdown")>>();
  import ListingRow from "./ListingRow.svelte";
  import ReplyActions from "./ReplyActions.svelte";
  import { donationDetails, expiryTime, monthLabel, type MonthHint } from "./donation";
  import { localIntent } from "./intent";
  import CircleCheck from "@lucide/svelte/icons/circle-check";
  import Stop from "@lucide/svelte/icons/square";

  import { getContext, onDestroy, onMount } from "svelte";
  import { post, type State, type Meal } from "./api";
  import Button from "./button.svelte";
  import Deadline from "./Deadline.svelte";
  import Quantity from "./Quantity.svelte";
  import Input from "./input.svelte";
  import X from "@lucide/svelte/icons/x";
  import Send from "@lucide/svelte/icons/arrow-up";
  import Down from "@lucide/svelte/icons/arrow-down";
  import Book from "@lucide/svelte/icons/book-open";
  import Clock from "@lucide/svelte/icons/clock-3";
  import Soup from "@lucide/svelte/icons/soup";
  let {
    s,
    jump,
    refresh,
  }: { s: State; jump: (tab: string, id?: number) => void; refresh: () => Promise<void> } =
    $props();
  type Turn = {
    key: string;
    q: string;
    text: string;
    ids: number[];
    intent: string;
    vote?: number;
    richText?: boolean;
  };
  type Draft = { title: string; qty: string; address: string; expires: string; hint?: MonthHint };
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
    controller = $state<AbortController>();
  let turns = $state<Turn[]>([]),
    text = $state(""),
    busy = $state(false),
    compactDraft = $state(false),
    draft = $state<Draft>(),
    review = $state<Review>(),
    issue = $state(""),
    capacity = $state<number>(),
    follow = $state(true),
    suspended = $state(false),
    height = $state(0);
  const draftExpiry = $derived(draft?.hint ? expiryTime(draft.hint) : draft?.expires || "");
  const blank = () => ({ title: "", qty: "", address: s.me?.address || "", expires: "" });
  let now = $state(Date.now());
  onMount(() => {
    const timer = setInterval(() => (now = Date.now()), 30000);
    return () => clearInterval(timer);
  });
  function deadline(ms: number, past: boolean) {
    const n = Math.ceil((ms - now) / 60000);
    if (past) return "Collected " + new Date(ms).toLocaleDateString();
    if (n <= 0) return "Expired";
    return (n >= 60 ? Math.floor(n / 60) + "h " : "") + (n % 60) + " min left";
  }
  const date = (v: string) => new Date(+v).toLocaleString();
  function tab(m: Meal) {
    return m.collected ? (ngo ? "2" : "1") : ngo && m.ngo ? "1" : "0";
  }
  function view(m: Meal) {
    dialog.close();
    jump(tab(m), m.id);
  }
  function launcher(node: HTMLButtonElement) {
    document.body.append(node);
    return { destroy: () => node.remove() };
  }

  let readingTop = 0;
  let frame = 0;
  let lastPaint = 0;
  function stopFollowing() {
    cancelAnimationFrame(frame);
    frame = 0;
    lastPaint = 0;
  }
  function trackScroll() {
    if (!dialog.open) return;
    readingTop = box.scrollTop;
    if (!frame) follow = box.scrollHeight - readingTop - box.clientHeight <= 48;
  }
  // Follow a moving end point once per frame. New chunks must not restart
  // an in-flight scroll or pull someone back down while reading history.
  function advance(time: number) {
    frame = 0;
    if (!dialog?.open || !follow) return;
    const remaining = box.scrollHeight - box.clientHeight - box.scrollTop;
    if (remaining <= 2 || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      box.scrollTop = box.scrollHeight;
      lastPaint = 0;
      return;
    }
    const elapsed = lastPaint ? Math.min(40, time - lastPaint) : 8;
    lastPaint = time;
    box.scrollTop += Math.max(1, remaining * (1 - Math.exp(-elapsed / 65)));
    frame = requestAnimationFrame(advance);
  }
  function end(force = false) {
    if (force) follow = true;
    if (dialog?.open && follow && !frame) frame = requestAnimationFrame(advance);
  }
  function observeThread(node: HTMLElement) {
    const observer = new ResizeObserver(() => end());
    observer.observe(node);
    return {
      destroy() {
        observer.disconnect();
        stopFollowing();
      },
    };
  }
  const memory =
    getContext<
      Map<
        string,
        { turns: Turn[]; draft?: Draft; suspended?: boolean; review?: Review; text: string }
      >
    >("assistant");
  onMount(() => {
    const key = [s.sim, s.me?.id, s.csrf].join("-");
    const saved = memory.get(key);
    memory.clear();
    if (saved) {
      turns = saved.turns;
      if (turns.some((t) => t.richText)) markdown ??= import("svelte-streamdown");
      draft = saved.draft;
      suspended = !!saved.suspended;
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
      memory.set(key, { turns, draft, suspended, review, text });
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
    suspended = !!draft;
    turns = [...turns.slice(-15), { key: crypto.randomUUID(), q, text: "", intent: "", ids: [] }];
    const t = turns[turns.length - 1];
    end(true);
    let intent = localIntent(q, ngo);
    const repeat = intent === "repeat";
    if (repeat) intent = "post";
    let sourceIds: number[] | undefined;
    let food = { title: "", qty: "" };
    try {
      if (intent === "greeting" || intent === "thanks") {
        t.intent = intent;
        const greeting = intent === "thanks" ? "You’re welcome!" : "Hi, " + s.me?.name + "!";
        t.text =
          greeting +
          (draft
            ? " Your donation draft is still here. Tap Resume draft to continue."
            : intent === "thanks"
              ? ""
              : ngo
                ? " Would you like to find a pickup or check your claims?"
                : " What would you like to share? You can say “20 servings of pasta”.");
        return;
      }
      if (intent === "options") {
        t.intent = "options";
        t.text = "Here’s what you can do in FoodAssist.";
        return;
      }
      if (s.chat && !prompts.includes(q) && !repeat) {
        markdown ??= import("svelte-streamdown");
        t.richText = true;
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
        suspended = false;
        if (draft && q === "Donate food") {
          t.text = "Continue your donation below.";
          return;
        }
        const last = repeat ? s.meals[0] : undefined;
        const details = donationDetails(q, food);
        draft = {
          ...blank(),
          ...details,
          title: last?.title || details.title,
          qty: last?.qty || details.qty,
        };
        if (details.hint) {
          t.text =
            "Best before " +
            monthLabel(details.hint) +
            ". Choose the " +
            (details.hint.day ? "time" : "day and time") +
            " to finish your donation.";
        }
        compactDraft = !!(draft.title && draft.qty && draft.address);
        t.text ||=
          draft.title && draft.qty
            ? "When is it best before?"
            : "What food are you sharing, and how much? You can also tell me in one message.";
        return;
      }
      if (!["listings", "history", "available", "claims", "recommend", "claim"].includes(intent)) {
        t.text ||= ngo
          ? "I can find available food, show your claims, or check pickup history. Which would help?"
          : "I can help you donate food, check your listings, or review previous donations. Which would you like?";
        return;
      }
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
      if (controller?.signal.aborted) {
        t.text ||= "Stopped.";
        return;
      }
      t.text ||= "I couldn't connect. Try again or choose a shortcut.";
    } finally {
      controller = undefined;
      busy = false;
      end();
    }
  }
  let progress = $state("");
  async function prepare(kind: string, id = 0) {
    if (busy || review) return;
    busy = true;
    issue = "";
    progress = "Preparing confirmation…";
    end(true);
    try {
      review = await post("approval", s.csrf, {
        kind,
        id: String(id),
        ...(kind === "post" && draft
          ? { title: draft.title, qty: draft.qty, address: draft.address, expires: draftExpiry }
          : {}),
      });
      draft = undefined;
    } catch (e) {
      issue = (e as Error).message;
    } finally {
      progress = "";
      busy = false;
      end();
    }
  }
  async function decide(answer: string) {
    if (!review || busy) return;
    busy = true;
    issue = "";
    const a = review;
    progress =
      answer !== "yes"
        ? "Updating…"
        : a.kind === "post"
          ? "Publishing…"
          : a.kind === "claim"
            ? "Claiming pickup…"
            : "Recording collection…";
    end(true);
    try {
      const r = await post("approval", s.csrf, { approval: a.approval, answer });
      review = undefined;
      if (answer === "edit") {
        compactDraft = false;
        draft = a.draft;
        return;
      }
      if (r.id) await refresh();
      turns.push({
        key: crypto.randomUUID(),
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
      progress = "";
      busy = false;
      end();
    }
  }
</script>

{#snippet fields(item: Draft)}
  <label>Food<Input required bind:value={item.title} placeholder="Vegetable biryani" /></label>
  <Quantity bind:value={item.qty} />
  <label>Pickup address<Input required bind:value={item.address} /></label>
{/snippet}

<button
  type="button"
  use:launcher
  class="orb"
  aria-label="Open FoodConnect assistant"
  onclick={() => {
    dialog.showModal();
    box.scrollTop = follow ? box.scrollHeight : readingTop;
  }}
>
  <svg width="28" height="28" viewBox="0 0 32 32" aria-hidden="true">
    <path
      fill="currentColor"
      d="M16 0C18 11 21 14 32 16C21 18 18 21 16 32C14 21 11 18 0 16C11 14 14 11 16 0Z"
    />
  </svg>
</button>
<dialog
  bind:this={dialog}
  aria-label="FoodConnect assistant"
  class="messenger"
  style:--vh={height + "px"}
>
  <div class="top">
    <h2>FoodAssist</h2>
    <button type="button" aria-label="Close assistant" onclick={() => dialog.close()}><X /></button>
  </div>
  <div
    class="thread"
    role="log"
    aria-label="FoodAssist conversation"
    bind:this={box}
    onscroll={trackScroll}
    onwheel={stopFollowing}
    ontouchstart={stopFollowing}
    onpointerdown={stopFollowing}
  >
    <div use:observeThread>
      {#if !turns.length}<div class="welcome">
          <h2>Hi, {s.me?.name}</h2>
          <p>{ngo ? "Looking for food to collect?" : "What would you like to share?"}</p>
        </div>{/if}
      {#each turns as t, i (t.key)}
        {#if t.q}<div class="bubble">{t.q}</div>{/if}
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

        <div class="reply">
          {#if t.intent.endsWith("-done")}<CircleCheck class="success inline-check" />{/if}
          {#if t.text && !t.richText}{t.text}{:else if t.text}{#await markdown}{t.text}{:then module}{#if module}<module.Streamdown
                  content={t.text}
                  allowedLinkPrefixes={[]}
                  allowedImagePrefixes={[]}
                  lineNumbers
                />{/if}{:catch}{t.text}{/await}{:else if busy && i === turns.length - 1}
            <span role="status">
              Thinking<span class="dots" aria-hidden="true">
                <span>•</span><span>•</span><span>•</span>
              </span>
            </span>
          {/if}
        </div>
        {#if t.intent === "options"}<div class="options">
            {#each prompts as option}<button
                disabled={busy || !!review}
                onclick={() => ask(option)}
              >
                {option}<span>→</span>
              </button>{/each}
          </div>{/if}
        {#if t.ids.length}<ListingRow ids={t.ids}>
            {#snippet card(id: number)}
              {@const m = s.meals.find((m) => m.id === id)}
              {#if m}<div class="result">
                  <b><Soup /> {m.title}</b><small>{m.qty} · {m.author}</small><small>
                    <Clock />
                    {deadline(m.collected || m.expires, !!m.collected)}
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
            {/snippet}
          </ListingRow>{/if}
        {#if t.intent === "impact"}<a class="link" href="/analytics/report/">View impact ↗</a>{/if}
        {#if t.intent === "capacity" && i === turns.length - 1}<Input
            type="number"
            min="1"
            aria-label="Serving capacity"
            bind:value={capacity}
          /><Button onclick={() => ask("Find a pickup")}>Find matches</Button>{/if}
        {#if t.q && t.text && (!busy || i < turns.length - 1)}<ReplyActions
            turn={t}
            csrf={s.csrf}
          />{/if}
      {/each}
      {#if draft && !suspended}
        <form
          class="result"
          onsubmit={(e) => {
            e.preventDefault();
            prepare("post");
          }}
        >
          <h3>Donate food</h3>
          {#if compactDraft}
            <details class="donation-details">
              <summary>{draft.title} · {draft.qty}<small>{draft.address} · Edit</small></summary>
              {@render fields(draft)}
            </details>
          {:else}
            {@render fields(draft)}
          {/if}
          <Deadline bind:expires={draft.expires} bind:hint={draft.hint} />
          <Button type="submit" disabled={busy || !(+draftExpiry > now)}>Review donation</Button>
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
            </Button>{#if review.kind === "post"}<button
                class="link"
                onclick={() => decide("edit")}
              >
                Edit
              </button>{/if}
          </div>
        </div>{/if}
      {#if progress}<p role="status">{progress}</p>{/if}
      {#if issue}<p role="alert">{issue}</p>{/if}
    </div>
  </div>
  {#if !follow}<button class="latest" aria-label="Latest message" onclick={() => end(true)}>
      <Down />
    </button>{/if}
  <div class="dock">
    <div class="suggestions">
      {#if draft && suspended}<Button
          disabled={busy}
          onclick={() => {
            suspended = false;
            end(true);
          }}
        >
          Resume draft
        </Button>{/if}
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
        placeholder="Ask FoodAssist…"
        aria-label="Ask FoodAssist"
        onkeydown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
            e.preventDefault();
            ask(text);
          }
        }}></textarea>{#if busy && controller}<Button
          aria-label="Stop response"
          onclick={() => controller?.abort()}
        >
          <Stop />
        </Button>{:else}<Button
          type="submit"
          aria-label="Send message"
          disabled={busy || !!review || !text.trim()}
        >
          <Send />
        </Button>{/if}
    </form>
    {#if s.chat}<small>FoodAssist can make mistakes.</small>{/if}
  </div>
</dialog>

<style>
  .top h2 {
    font-size: 21px;
    letter-spacing: -0.035em;
  }
  .options {
    display: grid;
    gap: 5px;
  }
  .options button {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 14px;
    color: var(--green);
    background: #f4f7f5;
    border-radius: 12px;
    font-weight: 550;
  }
  .reply :global(ul) {
    list-style: disc;
    padding-left: 20px;
  }
  .reply :global(ol) {
    list-style: decimal;
    padding-left: 20px;
  }
  .reply :global(p) {
    color: inherit;
    margin: 0;
  }
  .reply :global(pre) {
    overflow: auto;
  }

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
    inset: auto var(--assistant-right) var(--assistant-bottom) auto;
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
  .suggestions,
  .bubble {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .top {
    padding: 16px 18px;
    background: var(--green);
    color: white;
    border-bottom: 1px solid #deebe5;
  }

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

  .top button {
    margin-left: auto;
    color: white;
    background: #ffffff1a;
  }
  .thread {
    overflow-y: auto;
    overflow-anchor: none;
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
    background: #f0f1f3;
    white-space: pre-wrap;
    border-radius: 20px 20px 5px 20px;
  }

  .reply {
    margin: 10px 0;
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
  details {
    font-size: 13px;
    color: #50645b;
    margin-top: 10px;
  }
  details a {
    display: block;
    padding: 5px 0;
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
    border: 0;
    border-radius: 22px;
    padding: 8px;
    background: #f1f3f4;
  }
  textarea {
    caret-color: var(--green);
    border: none;
    background: transparent;
    box-shadow: none;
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
  .dots {
    margin-left: 0.3em;
  }
  @media (prefers-reduced-motion: no-preference) {
    .dots span {
      animation: thinking 800ms linear infinite;
    }
    .dots span:nth-child(2) {
      animation-delay: 80ms;
    }
    .dots span:nth-child(3) {
      animation-delay: 160ms;
    }
    @keyframes thinking {
      0%,
      100% {
        opacity: 0.3;
      }
      50% {
        opacity: 1;
      }
    }
    .messenger {
      --closed: translateY(30px) scale(0.9);
      transform-origin: bottom right;
      opacity: 0;
      transform: var(--closed);
      transition:
        opacity 180ms var(--ease-exit),
        transform 210ms var(--ease-exit);
    }
    .messenger:not([open]) {
      pointer-events: none;
    }
    .messenger[open] {
      opacity: 1;
      transform: none;
      transition:
        opacity 240ms var(--ease-smooth),
        transform 340ms var(--ease-smooth);
    }
    .messenger::backdrop {
      opacity: 0;
      transition: opacity 200ms ease;
    }
    .messenger[open]::backdrop {
      opacity: 1;
    }
    @supports (transition-behavior: allow-discrete) {
      .messenger:not([open]),
      .messenger:not([open])::backdrop {
        transition:
          opacity 195ms var(--ease-exit),
          transform 225ms var(--ease-exit),
          display 225ms allow-discrete,
          overlay 225ms allow-discrete;
      }
    }
    @starting-style {
      .messenger[open],
      .messenger[open]::backdrop {
        opacity: 0;
      }
      .messenger[open] {
        transform: var(--closed);
      }
    }
    @supports (interpolate-size: allow-keywords) {
      details {
        interpolate-size: allow-keywords;
      }
      details::details-content {
        overflow: clip;
        block-size: 0;
        opacity: 0;
        transition:
          block-size 265ms var(--ease-smooth),
          opacity 180ms ease,
          content-visibility 265ms allow-discrete;
      }
      details[open]::details-content {
        block-size: auto;
        opacity: 1;
        overflow-clip-margin: 7px;
      }
    }
    @keyframes turn-in {
      from {
        opacity: 0;
        transform: translateY(15px);
      }
    }
    .bubble,
    .reply,
    .options,
    .result {
      animation: turn-in 295ms var(--ease-smooth) backwards;
    }
    .reply {
      animation-delay: 65ms;
    }
    .result,
    .options {
      animation-delay: 110ms;
    }
    @media (max-width: 700px) {
      .messenger {
        --closed: translateY(100%);
      }
      .messenger[open] {
        transition:
          transform 395ms cubic-bezier(0.32, 0.05, 0.12, 1),
          opacity 145ms ease-in;
      }
      @supports (transition-behavior: allow-discrete) {
        .messenger:not([open]) {
          transition:
            transform 285ms cubic-bezier(0.4, 0, 0.65, 0.9),
            opacity 150ms 135ms ease-in,
            display 285ms allow-discrete,
            overlay 285ms allow-discrete;
        }
      }
    }
  }
</style>

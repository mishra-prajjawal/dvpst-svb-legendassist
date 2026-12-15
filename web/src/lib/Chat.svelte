<script lang="ts">
  import Input from "./input.svelte";
  import Button from "./button.svelte";
  import Send from "@lucide/svelte/icons/send";
  import { onDestroy } from "svelte";
  let {
    csrf,
    role,
    capacity,
    navigate,
  }: { role: string; csrf: string; capacity?: number; navigate: (tab: string) => void } = $props();
  let text = $state(""),
    busy = $state(false),
    turns = $state<{ question: string; reply: string }[]>([]),
    intent = $state("");
  const links: Record<string, [string, string]> = $derived.by(() => {
    if (role === "Admin")
      return {
        verify: ["0", "Review requests"],
        users: ["1", "Manage users"],
        donations: ["2", "View donations"],
      } as Record<string, [string, string]>;
    if (role === "Donor")
      return {
        post: ["post", "Post donation"],
        listings: ["0", "Open listings"],
        history: ["1", "Review history"],
      } as Record<string, [string, string]>;
    return {
      recommend: ["0", "View available food"],
      available: ["0", "View available food"],
      claim: ["0", "View available food"],
      claims: ["1", "Open my claims"],
      history: ["2", "Review history"],
    } as Record<string, [string, string]>;
  });
  let controller: AbortController;
  onDestroy(() => controller?.abort());
  async function ask(e: SubmitEvent) {
    e.preventDefault();
    if (busy || !text.trim()) return;
    controller = new AbortController();
    const question = text.trim();
    text = "";
    intent = "";
    busy = true;
    turns = [...turns.slice(-3), { question, reply: "" }];
    const turn = turns[turns.length - 1];
    try {
      const r = await fetch("/api/v1/chat", {
        method: "POST",
        signal: controller.signal,
        headers: {
          "content-type": "application/json",
          "x-csrftoken": csrf,
          accept: "application/json",
        },
        body: JSON.stringify({ message: question, capacity: String(capacity || 0) }),
      });
      if (!r.ok || !r.body) {
        turn.reply =
          "Chat unavailable. Try the shortcuts above or a shorter question without private details.";
        return;
      }
      intent = r.headers.get("x-intent") || "";
      const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        turn.reply += value;
      }
    } catch {
      turn.reply += " Connection interrupted. Please try again.";
    } finally {
      busy = false;
    }
  }
</script>

<div class="chat">
  <b>Ask FoodConnect</b>
  <small>AI replies · Messages are sent to OpenAI and stored. Leave out personal details.</small>
  {#each turns as t}<p class="question">{t.question}</p>
    <p>{t.reply || "Thinking…"}</p>{/each}
  {#if !busy && Object.hasOwn(links, intent)}<Button
      variant="secondary"
      onclick={() => navigate(links[intent][0])}
    >
      {links[intent][1]}
    </Button>{/if}
  <form class="row" onsubmit={ask}>
    <Input
      aria-label="Ask FoodConnect"
      placeholder="What can I help with?"
      maxlength={1000}
      bind:value={text}
    /><Button type="submit" disabled={busy || !text.trim()} aria-label="Send message">
      <Send />
    </Button>
  </form>
</div>

<script lang="ts">
  import { Popover, Tooltip } from "bits-ui";
  import Button from "./button.svelte";
  import Copy from "@lucide/svelte/icons/copy";
  import Check from "@lucide/svelte/icons/check";
  import Like from "@lucide/svelte/icons/thumbs-up";
  import Dislike from "@lucide/svelte/icons/thumbs-down";
  import { post } from "./api";
  let { turn, csrf }: { turn: { key: string; text: string; vote?: number }; csrf: string } =
    $props();
  let open = $state(false),
    reason = $state(""),
    comment = $state(""),
    busy = $state(false),
    issue = $state(""),
    copied = $state(false);
  async function save(v: number) {
    if (busy) return;
    busy = true;
    issue = "";
    try {
      await post("chat-feedback", csrf, {
        turn: turn.key,
        vote: String(v),
        reason: v === -1 ? reason : "",
        comment: v === -1 ? comment : "",
      });
      turn.vote = v;
      open = false;
      comment = "";
      reason = "";
    } catch {
      issue = "Couldn't save your feedback.";
    } finally {
      busy = false;
    }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(turn.text);
      copied = true;
      setTimeout(() => (copied = false), 2000);
    } catch {
      issue = "Clipboard unavailable.";
    }
  }
</script>

<div class="toolbar">
  <Tooltip.Provider delayDuration={300}>
    {#each ["Copy", "Good response", "Bad response"] as label, i}
      <Popover.Root
        open={i === 2 && open}
        onOpenChange={(v) => {
          if (i === 2) open = v;
        }}
      >
        <Tooltip.Root>
          <Tooltip.Trigger>
            {#snippet child({ props })}
              <Popover.Trigger disabled={i !== 2}>
                {#snippet child({ props: trigger })}
                  <Button
                    {...props}
                    {...i === 2 ? trigger : {}}
                    variant="ghost"
                    size="icon-sm"
                    aria-label={label}
                    aria-pressed={i ? turn.vote === (i === 1 ? 1 : -1) : undefined}
                    disabled={busy}
                    onclick={(e) => {
                      if (i === 0) copy();
                      else if (i === 1) save(turn.vote === 1 ? 0 : 1);
                      else if (turn.vote === -1) {
                        e.preventDefault();
                        save(0);
                      } else open = !open;
                    }}
                  >
                    {#if i === 0}{#if copied}<Check />{:else}<Copy />{/if}{:else if i === 1}<Like
                      />{:else}<Dislike />{/if}
                  </Button>
                {/snippet}
              </Popover.Trigger>
            {/snippet}
          </Tooltip.Trigger>
          <Tooltip.Content class="tip" side="top">{label}</Tooltip.Content>
        </Tooltip.Root>
        {#if i === 2}<Popover.Content
            class="feedback-box"
            side="top"
            align="start"
            onEscapeKeydown={(e) => e.stopPropagation()}
          >
            <form
              onsubmit={(e) => {
                e.preventDefault();
                save(-1);
              }}
            >
              <b>What went wrong?</b>
              {#each ["Incorrect information", "Wrong listing", "Not helpful", "Other"] as option}
                <label><input type="radio" bind:group={reason} value={option} />{option}</label>
              {/each}
              <textarea
                placeholder="Additional details (optional)"
                aria-label="Additional details"
                maxlength="500"
                bind:value={comment}></textarea>
              {#if issue}<small role="alert">{issue}</small>{/if}
              <div class="actions">
                <Button variant="ghost" onclick={() => (open = false)}>Cancel</Button><Button
                  type="submit"
                  disabled={!reason || busy}
                >
                  Submit
                </Button>
              </div>
            </form>
          </Popover.Content>{/if}
      </Popover.Root>
    {/each}
  </Tooltip.Provider>
  {#if issue && !open}<small role="status">{issue}</small>{/if}
</div>

<style>
  .toolbar {
    display: flex;
    align-items: center;
    margin: 6px 0 18px;
    gap: 3px;
  }
  .toolbar > :global(.cn-button) {
    width: 36px;
    height: 36px;
    min-height: 0;
    padding: 0;
    border-radius: 50%;
    color: #52625b;
  }
  .toolbar > :global(.cn-button:hover),
  .toolbar > :global([aria-pressed="true"]) {
    background: #e3f3ea;
    color: #005c39;
  }
  :global(.tip) {
    background: #17251f;
    color: white;
    border-radius: 8px;
    font-size: 12px;
    padding: 5px 9px;
  }
  :global(.feedback-box) {
    background: white;
    width: min(300px, 90vw);
    padding: 16px;
    border-radius: 18px;
    box-shadow: 0 6px 40px #0b291e30;
  }
  form {
    display: grid;
    gap: 8px;
  }
  label {
    display: flex;
    align-items: center;
    gap: 8px;
    font-weight: 400;
  }
  input {
    width: 18px;
    height: 18px;
    min-height: 0;
    margin: 0;
    accent-color: var(--green);
  }
  .actions {
    justify-content: space-between;
  }
  @media (max-width: 700px) {
    :global([data-bits-floating-content-wrapper]:has(> .feedback-box)) {
      position: fixed !important;
      transform: none !important;
      inset: auto 0 0 !important;
      z-index: 10 !important;
    }
    :global(.feedback-box) {
      position: relative;
      max-height: 80dvh;
      overflow: auto;
      inset: auto 0 0;
      width: 100vw;
      border-radius: 22px 22px 0 0;
      padding-bottom: max(20px, env(safe-area-inset-bottom));
    }
  }
  @media (prefers-reduced-motion: no-preference) {
    :global(.feedback-box[data-state="open"]) {
      transform-origin: var(--bits-popover-content-transform-origin);
      animation: feedback 160ms var(--ease-enter);
    }
    @keyframes feedback {
      from { opacity: 0; transform: scale(.96); }
    }
    @media (max-width: 700px) {
      :global(.feedback-box[data-state="open"]) {
        animation: sheet 250ms var(--ease-smooth);
      }
      @keyframes sheet {
        from { transform: translateY(100%); }
      }
    }
  }
</style>

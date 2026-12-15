<script lang="ts">
  import { tick, untrack } from "svelte";
  import { post, type State } from "./api";
  import Button from "./button.svelte";
  import Input from "./input.svelte";
  import CircleCheck from "@lucide/svelte/icons/circle-check";
  import Quantity from "./Quantity.svelte";
  import Deadline from "./Deadline.svelte";
  import Soup from "@lucide/svelte/icons/soup";
  import Clock from "@lucide/svelte/icons/clock";
  import MapPin from "@lucide/svelte/icons/map-pin";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import LocateFixed from "@lucide/svelte/icons/locate-fixed";
  let { s }: { s: State } = $props();
  let step = $state(0),
    title = $state(""),
    qty = $state(""),
    date = $state(""),
    address = $state(untrack(() => s.me?.address || "")),
    message = $state(""),
    busy = $state(false);
  let panel: HTMLElement;
  const stages = ["Food", "Timing", "Review"];
  const headings = [
    "What are you sharing?",
    "Set the best-before time",
    "Review your donation",
    "Thank you!",
  ];
  const icons = [Soup, Clock, MapPin, CircleCheck];

  async function changeStep(next: number) {
    step = next;
    message = "";
    await tick();
    const heading = panel.querySelector<HTMLElement>("[aria-current=step] h1");
    heading?.focus({ preventScroll: true });
    if (panel.getBoundingClientRect().top < (document.querySelector("header")?.offsetHeight ?? 0)) {
      panel.scrollIntoView({
        block: "start",
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      });
    }
  }
  function locate() {
    if (!navigator.geolocation) {
      message = "Please type a pickup address.";
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        address = coords.latitude.toFixed(5) + ", " + coords.longitude.toFixed(5);
      },
      () => (message = "Location unavailable. Enter your address manually.")
    );
  }
  async function submit(e: SubmitEvent) {
    e.preventDefault();
    if (busy || step === 3) return;
    message = "";
    if (!step && !title.trim()) return (message = "Enter the food name.");
    if (!step && !(parseInt(qty) > 0)) return (message = "Enter a positive quantity.");
    if (step && !(+date > Date.now())) {
      if (step === 2) changeStep(1);
      return (message = "Choose a future time.");
    }
    if (step < 2) {
      changeStep(step + 1);
      return;
    }
    const body = new FormData(e.currentTarget as HTMLFormElement);
    body.set("expires", date);
    busy = true;
    try {
      await post("post", s.csrf, body);
      changeStep(3);
    } catch (e) {
      message = (e as Error).message;
    } finally {
      busy = false;
    }
  }
</script>

<section class="form panel donation" bind:this={panel}>
  <ol aria-label="Donation progress">
    {#each stages as stage, i}
      <li aria-current={i === step ? "step" : undefined} class:reached={i <= step}>{stage}</li>
    {/each}
  </ol>
  <form onsubmit={submit}>
    <!-- The panels share one grid cell. The tallest one reserves space for the
         controls, and keeping the file input mounted preserves the selected photo. -->
    <div class="steps">
      {#each headings as label, i}
        {@const Icon = icons[i]}
        <div
          class="stage"
          class:past={i < step}
          inert={step !== i}
          aria-current={step === i ? "step" : undefined}
        >
          <div class="symbol"><Icon aria-hidden="true" /></div>
          <h1 tabindex="-1">{label}</h1>
          {#if i === 0}
            <label>
              Food name<Input
                name="title"
                required={step === 0}
                bind:value={title}
                placeholder="Vegetable biryani"
              />
            </label>
            <Quantity bind:value={qty} />
          {:else if i === 1}
            <p class="food-summary"><Soup />{title} · {qty}</p>
            <Deadline bind:expires={date} required={step === 1} />
            {#if !s.sim}
              <label>
                Photo · optional<Input type="file" name="photo" accept="image/png,image/jpeg" />
              </label>
            {/if}
          {:else if i === 2}
            <div class="recap">
              <div>
                <Soup />
                <div><b>{title}</b><small>{qty}</small></div>
                <button type="button" class="link" onclick={() => changeStep(0)}>Edit food</button>
              </div>
              <div>
                <Clock />
                <div>
                  <small>Best before</small>{date
                    ? new Date(+date).toLocaleString([], {
                        dateStyle: "medium",
                        timeStyle: "short",
                      })
                    : "Choose a time"}
                </div>
                <button type="button" class="link" onclick={() => changeStep(1)}>Edit time</button>
              </div>
            </div>
            <label>
              Pickup address<Input name="address" required={step === 2} bind:value={address} />
            </label>
            {#if !s.sim}<Button variant="secondary" onclick={locate}>
                <LocateFixed /> Use location
              </Button>{/if}
          {:else}
            <p>{title} is available for pickup.</p>
            <Button href="/dashboard/">Track donation</Button>
          {/if}
        </div>
      {/each}
    </div>
    <div class="controls">
      {#if message}<p role="alert">{message}</p>{/if}
      <div class="navigation" class:first={step === 0} class:final={step === 3} inert={step === 3}>
        <div>
          <Button disabled={busy || !step} variant="ghost" onclick={() => changeStep(step - 1)}>
            Back
          </Button>
        </div>
        <Button type="submit" disabled={busy || step === 3}>
          {#if busy}<span role="status">Publishing donation…</span>
          {:else if step === 2}Post donation <CircleCheck />
          {:else}Continue <ArrowRight />{/if}
        </Button>
      </div>
    </div>
  </form>
</section>

<style>
  .donation {
    width: min(100%, 34rem);
    padding: clamp(1.2rem, 4vw, 2.5rem);
    gap: 1.7rem;
  }
  ol,
  .recap > div {
    display: flex;
    align-items: center;
    gap: 0.75rem;
  }
  li {
    flex: 1;
    color: var(--muted);
    font-size: 0.84rem;
    font-weight: 600;
  }
  li::before {
    content: "";
    display: block;
    height: 4px;
    border-radius: 4px;
    background: var(--edge);
    margin-bottom: 0.5rem;
  }
  .reached {
    color: var(--green);
  }
  li {
    position: relative;
  }
  li::after {
    content: "";
    position: absolute;
    inset: 0 0 auto;
    height: 4px;
    border-radius: 4px;
    background: var(--green);
    transform-origin: left;
    transform: scaleX(0);
  }
  .reached::after {
    transform: scaleX(1);
  }
  @media (max-width: 480px) {
    .donation {
      margin: 0 auto;
      gap: 1.1rem;
    }
  }
  .donation {
    scroll-margin-top: 10rem;
  }
  .steps {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    min-width: 0;
    overflow: clip;
    overflow-clip-margin: 9px;
  }
  .stage {
    grid-area: 1/1;
    min-width: 0;
    display: grid;
    gap: 1rem;
    align-content: start;
    overflow-wrap: anywhere;
    transform: translateX(0);
    opacity: 1;
  }
  .stage[inert] {
    visibility: hidden;
    opacity: 0;
    transform: translateX(42px);
  }
  .stage.past {
    transform: translateX(-42px);
  }
  .recap > div:first-child > div {
    min-height: 2.9em;
  }
  .recap > div:nth-child(2) > div {
    min-height: 4.4em;
  }
  .food-summary {
    color: var(--green);
    font-weight: 580;
    background: #f1f6f3;
    padding: 0.75rem 1rem;
    border-radius: 0.8rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .recap > div > div {
    min-width: 0;
  }
  .stage:last-child {
    align-content: center;
    justify-items: center;
    text-align: center;
  }
  .stage:last-child .symbol {
    width: 4rem;
    height: 4rem;
    border-radius: 50%;
  }
  .navigation.final {
    visibility: hidden;
    opacity: 0;
  }
  .navigation {
    display: grid;
    grid-template-columns: 5rem minmax(0, 1fr);
    gap: 0;
    margin-top: 0.6rem;
  }
  .navigation > div {
    min-width: 0;
    opacity: 1;
  }
  .navigation.first {
    grid-template-columns: 0rem minmax(0, 1fr);
  }
  .navigation.first > div {
    visibility: hidden;
    opacity: 0;
  }
  .navigation :global(button) {
    min-width: 0;
  }
  .navigation :global([type="submit"]) {
    white-space: normal;
  }
  .symbol {
    display: grid;
    place-items: center;
    width: 3rem;
    height: 3rem;
    background: var(--soft);
    border-radius: 1rem;
    color: var(--green);
  }
  .symbol :global(svg) {
    width: 26px;
    height: 26px;
    margin: 0;
  }
  h1 {
    font-size: clamp(1.65rem, 5vw, 2rem);
    outline: none;
  }
  .recap {
    background: #f3f7f5;
    border-radius: 1rem;
    padding: 0 1rem;
    overflow-wrap: anywhere;
  }
  .recap > div {
    padding: 0.9rem 0;
    font-size: 0.93rem;
  }
  .recap > div + div {
    border-top: 1px solid var(--edge);
  }
  .recap button {
    margin-left: auto;
    white-space: nowrap;
  }
  small {
    display: block;
  }
  @media (prefers-reduced-motion: no-preference) {
    li {
      transition: color 220ms var(--ease-smooth);
    }
    li::after {
      transition: transform 360ms var(--ease-smooth);
    }
    .stage {
      transition:
        transform 340ms var(--ease-smooth),
        opacity 205ms 95ms var(--ease-enter);
    }
    .stage[inert] {
      transition:
        transform 245ms var(--ease-smooth),
        opacity 145ms var(--ease-exit),
        visibility 0s 245ms;
    }
    .navigation {
      transition:
        grid-template-columns 300ms var(--ease-smooth),
        opacity 150ms var(--ease-exit);
    }
    .navigation > div {
      transition: opacity 130ms 165ms var(--ease-enter);
    }
    .navigation.first > div {
      transition:
        opacity 90ms var(--ease-exit),
        visibility 0s 90ms;
    }
  }
</style>

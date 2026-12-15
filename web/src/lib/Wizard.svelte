<script lang="ts">
  import { untrack } from "svelte";
  import { post, type State } from "./api";
  import Button from "./button.svelte";
  import Input from "./input.svelte";
  import CircleCheck from "@lucide/svelte/icons/circle-check";
  import LocateFixed from "@lucide/svelte/icons/locate-fixed";
  let { s }: { s: State } = $props();
  let step = $state(0),
    title = $state(""),
    qty = $state(""),
    date = $state(""),
    address = $state(untrack(() => s.me?.address || "")),
    message = $state(""),
    busy = $state(false);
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
    message = "";
    if (!step && !parseInt(qty)) return (message = "Enter a positive quantity.");
    if (step === 1 && !(Date.parse(date) > Date.now())) return (message = "Choose a future time.");
    if (step < 2) {
      step++;
      return;
    }
    const body = new FormData(e.currentTarget as HTMLFormElement);
    body.set("expires", String(Date.parse(date)));
    busy = true;
    try {
      await post("post", s.csrf, body);
      step = 3;
    } catch (e) {
      message = (e as Error).message;
    } finally {
      busy = false;
    }
  }
</script>

<section class="form panel">
  {#if step === 3}<CircleCheck class="success" />
    <h1>Thank you!</h1>
    <p>{title} is available for pickup.</p>
    <Button href="/dashboard/">Track donation</Button>
  {:else}
    <small>STEP {step + 1} OF 3</small><progress max="3" value={step + 1}></progress>
    <h1>{["List surplus food", "Time & photo", "Confirm pickup"][step]}</h1>
    <form onsubmit={submit}>
      <fieldset hidden={step !== 0}>
        <label>
          Food name<Input
            name="title"
            required
            bind:value={title}
            placeholder="Vegetable biryani"
          />
        </label><label>
          Quantity<Input name="qty" required bind:value={qty} placeholder="20 servings" />
        </label>
      </fieldset>
      <fieldset hidden={step !== 1}>
        <label>
          Best before<Input type="datetime-local" required={step === 1} bind:value={date} />
        </label>{#if !s.sim}<label>
            Photo · optional<Input type="file" name="photo" accept="image/png,image/jpeg" />
          </label>{/if}
      </fieldset>
      {#if step === 2}<p>{title} · {qty} · {new Date(date).toLocaleString()}</p>
        <label>Pickup address<Input name="address" required bind:value={address} /></label>
        {#if !s.sim}<Button variant="secondary" onclick={locate}>
            <LocateFixed /> Use location
          </Button>{/if}{/if}
      {#if message}<p role="alert">{message}</p>{/if}
      <Button type="submit" disabled={busy}>{step === 2 ? "Post donation" : "Continue"}</Button>
      {#if step}<Button
          variant="ghost"
          onclick={() => {
            step--;
            message = "";
          }}
        >
          Back
        </Button>{/if}
    </form>{/if}
</section>

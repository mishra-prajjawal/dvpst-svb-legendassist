<script lang="ts">
  import { goto } from "$app/navigation";
  import { onMount, untrack } from "svelte";
  import { post, type State } from "./api";
  import Button from "./button.svelte";
  import Input from "./input.svelte";
  import Password from "./Password.svelte";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import FlaskConical from "@lucide/svelte/icons/flask-conical";
  import ShieldCheck from "@lucide/svelte/icons/shield-check";
  import HandHeart from "@lucide/svelte/icons/hand-heart";
  import Store from "@lucide/svelte/icons/store";
  let { s }: { s: State } = $props();
  let ready = $state(false);
  onMount(() => {
    ready = true;
  });
  const signup = $derived(s.path === "signup");
  let username = $state(""),
    password = $state(""),
    confirm = $state(""),
    role = $state(untrack(() => s.role)),
    message = $state(""),
    busy = $state(false),
    open = $state(true);
  const hasLetter = $derived(/[^0-9]/.test(password));
  async function submit(e: SubmitEvent) {
    e.preventDefault();
    if (busy) return;
    busy = true;
    message = "";
    try {
      await post(
        signup ? "register" : "login",
        s.csrf,
        new FormData(e.currentTarget as HTMLFormElement)
      );
      await goto(signup ? "/login/" : "/dashboard/", { invalidateAll: true });
    } catch (e) {
      message = (e as Error).message;
      busy = false;
    }
  }
</script>

<section class="panel form account" class:demo={s.sim}>
  <div class="account-mark" aria-hidden="true">
    {#if s.sim}<FlaskConical />{:else if signup}<HandHeart />{:else}<ShieldCheck />{/if}
  </div>
  <h1>{signup ? "Create your account" : s.sim ? "Choose a demo user" : "Welcome back"}</h1>
  <p>
    {s.sim
      ? "Pick a profile to explore the shared simulation."
      : "Connect surplus food with your community."}
  </p>
  {#if s.sim}
    <div class="picker">
      <button
        class="link"
        aria-expanded={open}
        aria-controls="accounts"
        onclick={() => (open = !open)}
      >
        {open ? "Hide" : "Show"} all {s.actors.length} accounts
      </button>
      <div class="reveal-grid" inert={!open} id="accounts">
        <div>
          <div class="actors">
            {#each s.actors as actor}
              <button
                disabled={!ready}
                data-actor={actor.name}
                onclick={() => {
                  username = actor.name;
                  password = s.demoPass;
                  open = false;
                }}
              >
                {#if actor.role === "Admin"}<ShieldCheck />{:else if actor.role === "NGO"}<HandHeart
                  />{:else}<Store />{/if}
                <span>
                  {actor.name}<small>
                    {actor.role}
                    {actor.role === "NGO" ? (actor.verified ? "· Verified" : "· Pending") : ""}
                  </small>
                </span>
              </button>
            {/each}
          </div>
        </div>
      </div>
    </div>
  {:else}<Button variant="secondary" href="/login/?demo=true" data-sveltekit-reload>
      <FlaskConical /> Try demo
    </Button>{/if}
  <form method="post" onsubmit={submit}>
    <label>
      Username<Input name="username" autocomplete="username" required bind:value={username} />
    </label>
    <Password name="password" label="Password" login={!signup} bind:value={password} />
    {#if signup}
      <small>
        {password.length >= 8 ? "✓" : "○"} 8+ characters · {hasLetter ? "✓" : "○"} Include a non-digit
      </small>
      <Password name="confirm" label="Confirm password" bind:value={confirm} />
      {#if confirm}<span aria-live="polite">
          {confirm === password ? "Passwords match" : "Passwords do not match"}
        </span>{/if}
      <label>
        Account type<select name="role" bind:value={role}>
          <option>Donor</option><option>NGO</option>
        </select>
      </label>
      <label>Phone number<Input name="phone" type="tel" required /></label>
      <div>
        <label>Address<Input name="address" required /></label>
        <div class="reveal-grid" inert={role !== "NGO"}>
          <div>
            <label>
              Registration document · PDF under 5 MB<Input
                type="file"
                name="document"
                required={role === "NGO"}
                disabled={role !== "NGO"}
                accept="application/pdf"
              />
            </label>
          </div>
        </div>
      </div>
    {/if}
    {#if message}<p role="alert">{message}</p>{/if}
    <Button type="submit" disabled={!ready || busy || (signup && password !== confirm)}>
      {#if busy}<span role="status">{signup ? "Creating account…" : "Signing in…"}</span>
      {:else}{signup ? "Create account" : "Sign in"}{/if}<ArrowRight />
    </Button>
  </form>
  {#if !s.sim}<a class="link" href={signup ? "/login/" : "/signup/"}>
      {signup ? "Already registered? Sign in" : "Create an account"}
    </a>{/if}
</section>

<style>
  .picker {
    text-align: center;
  }
  .reveal-grid {
    display: grid;
    grid-template-rows: 1fr;
    opacity: 1;
  }
  .reveal-grid[inert] {
    grid-template-rows: 0fr;
    opacity: 0;
    visibility: hidden;
  }
  .reveal-grid > div {
    min-height: 0;
    overflow: clip;
    overflow-clip-margin: 7px;
  }
  .reveal-grid > div > * {
    margin-top: 1rem;
  }
  @media (prefers-reduced-motion: no-preference) {
    .reveal-grid {
      transition:
        grid-template-rows 320ms var(--ease-smooth),
        opacity 210ms 75ms var(--ease-enter);
    }
    .reveal-grid[inert] {
      transition:
        grid-template-rows 300ms var(--ease-smooth),
        opacity 175ms var(--ease-exit),
        visibility 0s 300ms;
    }
  }
</style>

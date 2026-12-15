<script lang="ts">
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
    busy = true;
    message = "";
    try {
      await post(
        signup ? "register" : "login",
        s.csrf,
        new FormData(e.currentTarget as HTMLFormElement)
      );
      location.assign(signup ? "/login/" : "/dashboard/");
    } catch (e) {
      message = (e as Error).message;
      busy = false;
    }
  }
</script>

<section class="panel form">
  <h1>{signup ? "Create your account" : s.sim ? "Choose a demo user" : "Welcome back"}</h1>
  <p>
    {s.sim
      ? "Pick a profile to explore the shared simulation."
      : "Connect surplus food with your community."}
  </p>
  {#if s.sim}
    <button class="link" onclick={() => (open = !open)}>
      {open ? "Hide" : "Show"} all {s.actors.length} accounts
    </button>
    {#if open}<div class="actors">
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
      </div>{/if}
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
      <label>Address<Input name="address" required /></label>
      {#if role === "NGO"}<label>
          Registration document · PDF under 5 MB<Input
            type="file"
            name="document"
            required
            accept="application/pdf"
          />
        </label>{/if}
    {/if}
    {#if message}<p role="alert">{message}</p>{/if}
    <Button type="submit" disabled={!ready || busy || (signup && password !== confirm)}>
      {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}<ArrowRight />
    </Button>
  </form>
  {#if !s.sim}<a class="link" href={signup ? "/login/" : "/signup/"}>
      {signup ? "Already registered? Sign in" : "Create an account"}
    </a>{/if}
</section>

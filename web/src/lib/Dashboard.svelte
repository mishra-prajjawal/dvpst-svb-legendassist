<script lang="ts">
  import { untrack } from "svelte";
  import { onMount } from "svelte";
  import { post, type State, type Meal } from "./api";
  import Button from "./button.svelte";
  import Input from "./input.svelte";
  import Tabs from "./tabs.svelte";
  import List from "./tabs-list.svelte";
  import Trigger from "./tabs-trigger.svelte";
  import Content from "./tabs-content.svelte";
  import Soup from "@lucide/svelte/icons/soup";
  import History from "@lucide/svelte/icons/history";
  import PackageCheck from "@lucide/svelte/icons/package-check";
  import Clock3 from "@lucide/svelte/icons/clock-3";
  import MapPin from "@lucide/svelte/icons/map-pin";
  import Phone from "@lucide/svelte/icons/phone";
  import Check from "@lucide/svelte/icons/check";
  import Plus from "@lucide/svelte/icons/plus";
  import Users from "@lucide/svelte/icons/users";
  import ShieldCheck from "@lucide/svelte/icons/shield-check";
  import Sparkles from "@lucide/svelte/icons/sparkles";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import Wifi from "@lucide/svelte/icons/wifi";
  import Store from "@lucide/svelte/icons/store";
  import X from "@lucide/svelte/icons/x";
  import Chat from "./Chat.svelte";
  let { s, refresh, live }: { s: State; refresh: () => Promise<void>; live: boolean } = $props();
  let admin = $derived(s.me?.role === "Admin"),
    ngo = $derived(s.me?.role === "NGO");
  let now = $state(Date.now()),
    tab = $state("0"),
    busy = $state(0),
    message = $state(""),
    query = $state(""),
    urgent = $state(false),
    survey = $state(
      untrack(() => (s.path.includes("feedback") ? Number(s.path.split("/").at(-1)) : 0))
    );
  let feed = $derived(
      s.meals.filter((m) => !m.ngo && m.expires > now).sort((a, b) => a.expires - b.expires)
    ),
    claims = $derived(s.meals.filter((m) => m.ngo && !m.collected)),
    history = $derived(
      s.meals.filter((m) => m.collected).sort((a, b) => b.collected! - a.collected!)
    );
  let pending = $derived(s.users.filter((u) => !u.verified));
  let groups = $derived(
    admin
      ? [pending, s.users, s.meals]
      : ngo
        ? [feed, claims, history]
        : [s.meals.filter((m) => !m.collected), history]
  );
  let labels = $derived(
    admin
      ? ["Verification", "Users", "Donations"]
      : ngo
        ? ["Available", "My claims", "History"]
        : ["Listings", "History"]
  );
  let icons = $derived(
    admin ? [ShieldCheck, Users, Soup] : [Soup, ...(ngo ? [PackageCheck] : []), History]
  );
  let page = $state(0);
  let visible = $derived(
    (admin
      ? s.meals
      : ngo && tab === "0"
        ? feed
        : tab === "1" && ngo
          ? claims
          : tab === "0"
            ? s.meals.filter((m) => !m.collected)
            : history
    ).filter(
      (m) =>
        !(urgent && tab === "0" && m.expires - now > 3600000) &&
        m.title.toLowerCase().includes(query.toLowerCase())
    )
  );
  let ai = $state(false),
    selected = $state(0),
    thinking = $state(false),
    more = $state(false),
    capacity = $state<number>(),
    skip = $state<number[]>([]),
    answer = $state("");
  let pick = $derived(feed.find((m) => m.id === selected));
  let assistant = $state(false);
  function jump(value: string) {
    assistant = false;
    if (value === "post") {
      location.assign("/donations/post/");
      return;
    }
    tab = value;
    query = "";
    page = 0;
    urgent = false;
  }
  function modal(node: HTMLDialogElement) {
    node.showModal();
  }
  const minutes = (m: Meal) => Math.max(0, Math.ceil((m.expires - now) / 60000));
  onMount(() => {
    const t = setInterval(() => (now = Date.now()), 10000);
    return () => clearInterval(t);
  });
  async function choose(next = false) {
    if (next && pick) skip.push(pick.id);
    else skip = [];
    thinking = true;
    more = false;
    answer = "";
    try {
      const result = await post("recommend", s.csrf, {
        capacity: String(capacity || 0),
        skip: skip.join(","),
      });
      selected = result.id;
      ai = result.ai;
      answer = selected
        ? "That pickup has just changed. Try again."
        : "No more matching pickups. Try another capacity.";
    } catch {
      answer = "Unable to check right now. Please try again.";
    } finally {
      thinking = false;
    }
  }
  async function act(action: string, id: number, answer = "") {
    if (busy) return;
    if (["reject", "ban"].includes(action) && !confirm("Confirm account change?")) return;
    busy = id;
    message = "";
    try {
      await post(action, s.csrf, { id: String(id), answer });
      await refresh();
      if (action === "claim") {
        tab = "1";
        assistant = false;
        message = "Claim confirmed. Your pickup details are ready.";
      } else if (action === "collect") {
        tab = "2";
        survey = id;
      } else if (action === "feedback") {
        survey = 0;
        message = "Thank you for your feedback.";
      } else message = "Account updated.";
      query = "";
      page = 0;
    } catch (e) {
      message = (e as Error).message;
      await refresh();
    } finally {
      busy = 0;
    }
  }
</script>

<div class="row heading">
  <div>
    <small>{s.me?.name} · {s.me?.role}</small>
    <h1>{admin ? "Community overview" : ngo ? "Food pickups" : "Your donations"}</h1>
  </div>
  {#if !admin && !ngo}<Button href="/donations/post/"><Plus /> Post donation</Button>{:else}<span
      class="badge"
    >
      <Wifi />{live ? "Live" : "Connecting"}
    </span>{/if}
</div>
{#if ngo && !s.me?.verified}<p class="warn">
    Verification pending. An administrator must approve your account before you can claim.
  </p>
{:else if ngo}
  <p class="summary">
    {feed.length} available · {feed.filter((m) => minutes(m) <= 60).length} expiring within an hour
  </p>
{:else}
  <div class="stats">
    {#each admin ? [["Users", s.users.length], ["Pending", pending.length], ["Available", feed.length], ["Servings saved", s.total]] : [["Impact score", s.leaders.find((x) => x.name === s.me?.name)?.score || 0], ["Rank", "#" + (1 + s.leaders.findIndex((x) => x.name === s.me?.name))], ["Collected", history.length]] as stat}<div
        class="panel"
      >
        <small>{stat[0]}</small><strong>{stat[1]}</strong>
      </div>{/each}
  </div>
{/if}
{#if !ngo || s.me?.verified}
  <button
    class="orb"
    title="Ask FoodConnect"
    aria-label="Open FoodConnect assistant"
    aria-haspopup="dialog"
    onclick={() => (assistant = true)}
  >
    <Sparkles />
  </button>
  {#if assistant}
    <dialog
      class="guide"
      use:modal
      onclose={() => (assistant = false)}
      aria-labelledby="guide-title"
    >
      <div class="row">
        <h2 id="guide-title"><Sparkles />FoodConnect</h2>
        <button aria-label="Close assistant" onclick={() => (assistant = false)}><X /></button>
      </div>
      <p>
        {ngo
          ? "I can help you choose a pickup, find your claims or review past collections."
          : admin
            ? "Review NGO documents before approving an account. You can also manage users and inspect donations."
            : "Post food with a quantity and pickup deadline. Track claimed items in Listings and collected meals in History."}
      </p>
      <div class="actions">
        {#if !admin && !ngo}<Button href="/donations/post/">Post donation</Button>{/if}
        {#each labels as label, i}<button class="chip" onclick={() => jump(String(i))}>
            {label}
          </button>{/each}
      </div>
      {#if s.chat}<Chat csrf={s.csrf} {capacity} role={s.me?.role || ""} navigate={jump} />{/if}
      {#if ngo}<div class="conversation">
          <p>How many servings can you collect? Leave this blank if you're flexible.</p>
          <form
            class="row"
            onsubmit={(e) => {
              e.preventDefault();
              choose();
            }}
          >
            <Input
              type="number"
              min="1"
              placeholder="Servings"
              aria-label="Serving capacity"
              bind:value={capacity}
            /><Button type="submit" disabled={thinking}>
              {thinking ? "Checking…" : "Find a pickup"}
            </Button>
          </form>
          {#if pick}<p>
              I'd suggest <b>{pick.title}</b>. There are {pick.qty} and {minutes(pick)} minutes left for
              pickup.
            </p>
            <small>{ai ? "OpenAI Decisions" : "Rule-based suggestion"}</small>
            {#if more}<p>
                {ai
                  ? "This choice weighs the pickup window and serving count."
                  : "It has the earliest deadline among your remaining matches."} Check whether you can
                reach {pick.address} before committing.
              </p>{/if}
            <div class="actions">
              <button class="link" onclick={() => (more = !more)}>Why this one?</button><button
                class="link"
                disabled={thinking}
                onclick={() => choose(true)}
              >
                Show another
              </button>
              <Button
                onclick={() => {
                  tab = "0";
                  urgent = false;
                  page = 0;
                  query = pick?.title || "";
                  assistant = false;
                }}
              >
                View pickup
              </Button>
            </div>
          {:else if answer}<p>{answer}</p>{/if}
        </div>{/if}
    </dialog>
  {/if}
{/if}
{#if message}<p class="notice" role="status">{message}</p>{/if}
<Tabs
  bind:value={tab}
  onValueChange={() => {
    query = "";
    page = 0;
    urgent = false;
  }}
>
  <List aria-label="Dashboard">
    {#each labels as label, i}{@const Icon = icons[i]}<Trigger value={String(i)}>
        <Icon />{label} <b>{groups[i].length}</b>
      </Trigger>{/each}
  </List>
  {#each labels as label, i}
    <Content value={String(i)}>
      {#if tab === String(i)}
        <div class="row tools">
          <h2>{ngo ? ["Available food feed", "My claims", "Pickup history"][i] : label}</h2>
          <div class="actions">
            <Input
              type="search"
              aria-label="Search"
              placeholder={admin && i < 2 ? "Find a user" : "Search food"}
              bind:value={query}
              oninput={() => (page = 0)}
            />
            {#if ngo && !i}<Button
                variant={urgent ? "default" : "secondary"}
                aria-pressed={urgent}
                onclick={() => {
                  urgent = !urgent;
                  page = 0;
                }}
              >
                Urgent
              </Button>{/if}
          </div>
        </div>
        {#if admin && i < 2}
          <section class="panel directory">
            {#each (i === 0 ? pending : s.users).filter((u) => u.name
                .toLowerCase()
                .includes(query.toLowerCase())) as u (u.id)}
              <div class="row">
                <div>
                  <b>{u.name}</b><small>
                    {u.role} · {u.banned ? "Banned" : u.verified ? "Verified" : "Pending"}
                  </small>
                </div>
                <div class="actions">
                  {#if !i}
                    {#if s.sim}<details>
                        <summary>Sample document</summary>Fictional certificate for {u.name}
                      </details>{:else if u.hasDoc}<a
                        class="link"
                        href={"/api/v1/document?id=" + u.id}
                        download
                      >
                        Document
                      </a>{/if}
                    <Button disabled={!!busy} onclick={() => act("verify", u.id)}>
                      Approve
                    </Button><Button variant="ghost" onclick={() => act("reject", u.id)}>
                      Reject
                    </Button>
                  {:else if u.role !== "Admin"}<Button
                      variant="secondary"
                      onclick={() => act("ban", u.id)}
                    >
                      {u.banned ? "Unban" : "Ban"}
                    </Button>{/if}
                </div>
              </div>
            {:else}<p>No matching accounts.</p>{/each}
          </section>
        {:else}
          <div class="cards">
            {#each visible.slice(page * 12, page * 12 + 12) as m (m.id)}
              <article class="panel meal" class:soon={!m.ngo && minutes(m) <= 60 && minutes(m) > 0}>
                <div class="row">
                  <span class="tile"><Soup /></span><span class="badge">
                    <Clock3 />{m.collected
                      ? "Collected"
                      : !minutes(m)
                        ? "Expired"
                        : m.ngo
                          ? "Claimed"
                          : minutes(m) <= 60
                            ? "Urgent · " + minutes(m) + " min"
                            : minutes(m) + " min left"}
                  </span>
                </div>
                {#if m.photo && s.me?.verified}<img
                    alt={m.title}
                    src={"/api/v1/photo?id=" + m.id}
                  />{/if}
                <h3>{m.title}</h3>
                <b>{m.qty}</b>
                <p><Store />{m.author}</p>
                {#if m.address}<p><MapPin />{m.address}</p>{/if}
                <small>
                  {m.collected ? "Collected" : "Best before"} · {new Date(
                    m.collected || m.expires
                  ).toLocaleString()}
                </small>
                {#if ngo && !m.ngo}<Button
                    disabled={!s.me?.verified || !!busy}
                    onclick={() => act("claim", m.id)}
                  >
                    {busy === m.id
                      ? "Claiming…"
                      : s.me?.verified
                        ? "Claim food"
                        : "Claim locked"}<ArrowRight />
                  </Button>
                {:else if ngo && !m.collected}
                  <div class="actions">
                    {#if s.sim}<Button
                        variant="secondary"
                        onclick={() => (message = "Simulated call · " + m.phone)}
                      >
                        <Phone /> Call now
                      </Button>{:else}<Button href={"tel:" + m.phone} variant="secondary">
                        <Phone /> Call now
                      </Button>{/if}<Button disabled={!!busy} onclick={() => act("collect", m.id)}>
                      <Check /> Collected
                    </Button>
                  </div>
                {:else if m.collected}
                  {#if m.feedback !== null}<p>Quality · {m.feedback ? "Acceptable" : "Reported"}</p>
                  {:else if ngo}<Button variant="secondary" onclick={() => (survey = m.id)}>
                      Give feedback
                    </Button>{/if}
                {/if}
              </article>
            {:else}<p class="panel">
                No matching listings. This view updates automatically.
              </p>{/each}
          </div>
          {#if page || visible.length > 12}<div class="actions">
              <Button disabled={!page} onclick={() => page--}>Previous</Button><Button
                disabled={(page + 1) * 12 >= visible.length}
                onclick={() => page++}
              >
                Next
              </Button>
            </div>{/if}
        {/if}{/if}
    </Content>
  {/each}
</Tabs>
{#if survey && history.some((m) => m.id === survey)}
  <dialog use:modal onclose={() => (survey = 0)}>
    <h2>Was the quality acceptable?</h2>
    <p>{history.find((m) => m.id === survey)?.title}</p>
    <div class="actions">
      {#each ["yes", "no"] as value}<Button
          disabled={!!busy}
          onclick={() => act("feedback", survey, value)}
        >
          {value === "yes" ? "Yes" : "No"}
        </Button>{/each}<Button variant="ghost" onclick={() => (survey = 0)}>Later</Button>
    </div>
  </dialog>
{/if}

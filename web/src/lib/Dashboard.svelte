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
  import Award from "@lucide/svelte/icons/award";
  import Leaf from "@lucide/svelte/icons/leaf";
  import Search from "@lucide/svelte/icons/search";
  import Soup from "@lucide/svelte/icons/soup";
  import History from "@lucide/svelte/icons/history";
  import PackageCheck from "@lucide/svelte/icons/package-check";
  import Clock3 from "@lucide/svelte/icons/clock-3";
  import MapPin from "@lucide/svelte/icons/map-pin";
  import Phone from "@lucide/svelte/icons/phone";
  import CircleCheck from "@lucide/svelte/icons/circle-check";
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
  import { tick } from "svelte";
  let target = $state(0);
  async function jump(value: string, id = 0) {
    tab = value;
    query = "";
    urgent = false;
    page = 0;
    target = id;
    await tick();
    if (id) {
      const index = visible.findIndex((m) => m.id === id);
      if (index < 0) {
        message = "That listing is no longer available.";
        return;
      }
      page = Math.floor(index / 12);
      await tick();
      const el = document.getElementById("meal-" + id);
      el?.focus({ preventScroll: true });
      el?.scrollIntoView({
        block: "center",
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      });
    }
  }
  onMount(() => {
    const q = new URLSearchParams(location.search);
    if (q.has("meal")) jump(q.get("tab") || "0", Number(q.get("meal")));
  });
  function modal(node: HTMLDialogElement) {
    node.showModal();
  }
  const minutes = (m: Meal) => Math.max(0, Math.ceil((m.expires - now) / 60000));
  onMount(() => {
    const t = setInterval(() => (now = Date.now()), 10000);
    return () => clearInterval(t);
  });
  const claimConfirmed = "Claim confirmed. Your pickup details are ready.";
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

        message = claimConfirmed;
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
    {#each admin ? [["Users", s.users.length], ["Pending", pending.length], ["Available", feed.length], ["Servings saved", s.total]] : [["Impact score", s.leaders.find((x) => x.name === s.me?.name)?.score || 0], ["Rank", "#" + (1 + s.leaders.findIndex((x) => x.name === s.me?.name))], ["Collected", history.length]] as stat, index}
      {@const Metric = (admin ? [Users,Clock3,Soup,Leaf] : [Leaf,Award,PackageCheck])[index]}
      <div
        class="panel"
      >
        <small><Metric aria-hidden="true" />{stat[0]}</small><strong>{stat[1]}</strong>
      </div>{/each}
  </div>
{/if}
{#if (ngo && s.me?.verified) || s.me?.role === "Donor"}<Chat {s} {jump} {refresh} />{/if}
{#if message}<p class="notice" role="status">
    {#if message === claimConfirmed}<CircleCheck class="success inline-check" />{/if}{message}</p>{/if}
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
            <div class="dashboard-search">
              <Search size={18} aria-hidden="true" />
              <Input
                type="search"
                aria-label="Search"
                placeholder={admin && i < 2 ? "Find a user" : "Search food"}
                bind:value={query}
                oninput={() => (page = 0)}
              />
            </div>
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
              <article
                tabindex="-1"
                id={"meal-" + m.id}
                style:outline={target === m.id ? "3px solid var(--green)" : undefined}
                class="panel meal"
                class:soon={!m.ngo && minutes(m) <= 60 && minutes(m) > 0}
              >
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
                <div class="meal-title"><h3>{m.title}</h3><b>{m.qty}</b></div>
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
                    {#if busy === m.id}<span role="status">Claiming…</span>
                    {:else}{s.me?.verified ? "Claim food" : "Claim locked"}{/if}<ArrowRight />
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
                      {#if busy === m.id}<span role="status">Recording collection…</span>
                      {:else}<Check /> Collected{/if}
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
    <p role="status"><CircleCheck class="success inline-check" />Collection recorded.</p>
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

<style>
  .dashboard-search {
    position: relative;
    display: flex;
    min-width: 0;
    flex: 1;
  }
  .dashboard-search :global(svg) {
    position: absolute;
    inset-inline-start: 0.85rem;
    top: 50%;
    transform: translateY(-50%);
    pointer-events: none;
    color: var(--muted-foreground, #53665e);
  }
  .dashboard-search :global(input[type="search"]) {
    padding-inline-start: 2.55rem;
  }
</style>

<script lang="ts">
  import { untrack } from "svelte";
  import "../../style.css";
  import { onMount } from "svelte";
  import { post, type State } from "$lib/api";
  import Account from "$lib/Account.svelte";
  import Dashboard from "$lib/Dashboard.svelte";
  import Wizard from "$lib/Wizard.svelte";
  import Button from "$lib/button.svelte";

  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import Soup from "@lucide/svelte/icons/soup";
  import HandHeart from "@lucide/svelte/icons/hand-heart";
  import PackageCheck from "@lucide/svelte/icons/package-check";
  import LogOut from "@lucide/svelte/icons/log-out";
  import MapPin from "@lucide/svelte/icons/map-pin";
  import FlaskConical from "@lucide/svelte/icons/flask-conical";
  import RotateCcw from "@lucide/svelte/icons/rotate-ccw";
  import Trophy from "@lucide/svelte/icons/trophy";
  let { data }: { data: State } = $props();
  let s = $state.raw(untrack(() => data)),
    live = $state(false),
    issue = $state("");
  let rev = 0;
  async function refresh() {
    const n = ++rev;
    try {
      const r = await fetch("/api/v1/state", { cache: "no-store" });
      if (!r.ok) throw Error();
      const next = await r.json();
      if (n !== rev) return;
      if(typeof next.sim!=="boolean"||!("me" in next))throw Error()
      if (next.me?.id !== s.me?.id || next.sim !== s.sim) {
        const check=await fetch("/api/v1/state",{cache:"no-store",credentials:"same-origin"})
        if(!check.ok||n!==rev)return
        const current=await check.json()
        if(n!==rev||current.sim!==next.sim||current.me?.id!==next.me?.id)return
        location.replace(current.me?"/dashboard/":"/login/");
        return;
      }
      s = { ...s, ...next };
      issue = "";
    } catch {
      issue = "Connection interrupted. Reconnecting…";
    }
  }
  async function account(action: string) {
    if (action === "reset" && !confirm("Reset the simulation for everyone?")) return;
    try {
      await post(action, s.csrf);
      location.assign(action === "reset" ? "/login/" : "/");
    } catch {
      issue = "Refresh and try again.";
    }
  }
  onMount(() => {
    if (!s.me) return;
    const stream = new EventSource("/events/stream/");
    let timer: ReturnType<typeof setTimeout>;
    stream.onopen = () => (live = true);
    stream.onerror = () => {
      live = false;
      clearTimeout(timer);
      timer = setTimeout(refresh, 2500);
    };
    stream.onmessage = () => {
      clearTimeout(timer);
      timer = setTimeout(refresh, 60);
    };
    window.addEventListener("focus", refresh);
    return () => {
      clearTimeout(timer);
      stream.close();
      window.removeEventListener("focus", refresh);
    };
  });
</script>

<svelte:head>
  <link rel="icon" href="/icon.svg" /><title>FoodConnect · {s.path || "Share food"}</title>
</svelte:head>
<header>
  {#if s.sim}<div class="strip">
      <b><FlaskConical /> This is a simulation</b><a href="/login/">
        {s.me ? "Switch account" : "Demo users"}
      </a><button onclick={() => account("reset")}>
        <RotateCcw /> Reset demo
      </button>{#if !s.demoOnly}<a href="/?demo=false">Exit demo</a>{/if}
    </div>{/if}
  <nav class="rail">
    <a href="/" class="brand">
      <svg width="32" height="32" viewBox="0 0 32 32" fill="currentColor" aria-hidden="true">
        <path d="M1 16h30a15 15 0 0 1-30 0M16 14Q15 2 29 1Q29 14 16 14M14 14Q4 14 4 5Q14 5 14 14" />
      </svg>FoodConnect
    </a>
    {#if s.me}<a
        href="/dashboard/"
        aria-current={(s.path.includes("donations/") && !s.path.includes("post")) ||
        s.path.includes("admin-panel")
          ? "page"
          : undefined}
      >
        Dashboard
      </a><a href="/analytics/report/" aria-current={s.path==="analytics/report" ? "page":undefined}>Impact</a><button
        aria-label="Sign out"
        onclick={() => account("logout")}
      >
        <LogOut />
      </button>
    {:else if s.sim}<Button href="/login/">Choose account</Button>
    {:else}<a href="/login/">Sign in</a><Button href="/signup/">Join now</Button>{/if}
  </nav>
</header>
<main class="rail">
  {#if issue}<p role="alert">{issue}</p>{/if}
  {#if s.path === ""}
    <section class="hero">
      <div>
        <b><MapPin /> Local food sharing</b>
        <h1>Share food.<br /><em>Feed people.</em></h1>
        <p>
          Connect with verified organizations nearby to share surplus meals before they go to waste.
        </p>
        <div class="actions">
          {#if s.me}<Button href="/dashboard/">
              Open dashboard <ArrowRight />
            </Button>{:else if s.sim}<Button href="/login/">
              Explore demo <ArrowRight />
            </Button>{:else}<Button href="/signup/?role=Donor">
              Donate food <ArrowRight />
            </Button><Button variant="secondary" href="/signup/?role=NGO">Find food</Button>{/if}
        </div>
      </div>
      <img
        src="/meal1200.webp"
        srcset="/meal640.webp 640w,/meal1200.webp 1200w"
        sizes="(max-width:760px) 100vw,50vw"
        alt="Volunteers sharing a bowl of rice and vegetables"
      />
    </section>
    <h2>How it works</h2>
    <div class="stats">
      {#each [Soup, HandHeart, PackageCheck] as Icon, i}<article class="panel">
          <Icon />
          <h3>{["Post a meal", "Match with an NGO", "Confirm pickup"][i]}</h3>
          <p>
            {[
              "Share the quantity and pickup window.",
              "A verified recipient claims your donation.",
              "The recipient records collection and quality.",
            ][i]}
          </p>
        </article>{/each}
    </div>
  {:else if ["login", "signup"].includes(s.path)}<Account {s} />
  {:else if s.path === "donations/post"}<Wizard {s} />
  {:else if s.path === "docs"}<h1>Documentation</h1>
    <div class="actions">
      {#each s.docs as doc}<a class="link" href={"/docs/?doc=" + doc}>
          {doc.replaceAll("_", " ")}
        </a>{/each}
    </div>
    <pre class="panel">{s.content}</pre>
  {:else if s.path !== "analytics/report"}<Dashboard {s} {refresh} {live} />{/if}
  {#if !s.path || s.path === "analytics/report"}
    {#if s.path}<h1>Community impact</h1>{:else}<h2>Community impact</h2>{/if}
    <div class="stats">
      {#each [["Servings rescued", s.total], ["Estimated weight", (s.total * 0.3).toFixed(1) + " kg"], ["Members", s.members], ["Quality approval", s.quality === null ? "—" : s.quality + "%"]] as stat}<div
          class="panel"
        >
          <small>{stat[0]}</small><strong>{stat[1]}</strong>
        </div>{/each}
    </div>
    <div class="cards">
      <section class="panel">
        <h2><Trophy /> Top donors</h2>
        {#each s.leaders.filter((x) => x.score).slice(0, 10) as x, i}<div class="row line">
            <span>{i + 1}. {x.name}</span><b>{x.score} pts</b>
          </div>{:else}<p>First collections will appear here.</p>{/each}
      </section>
      <section class="panel">
        <h2>Servings by month</h2>
        {#each s.months as m}<div class="row line">
            <small>{m.month}</small><progress
              aria-label={m.month}
              value={m.total}
              max={Math.max(1, ...s.months.map((x) => x.total))}
            ></progress><b>{m.total}</b>
          </div>{/each}
      </section>
    </div>
  {/if}
</main>
<footer class="rail">FoodConnect © 2026 · <a href="/docs/">Documentation</a></footer>

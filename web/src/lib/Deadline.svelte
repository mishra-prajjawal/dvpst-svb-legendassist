<script lang="ts">
  import Input from "./input.svelte";
  import Clock from "@lucide/svelte/icons/clock";
  import { daysInMonth, monthLabel, expiryTime, type MonthHint } from "./donation";
  let {
    expires = $bindable(""),
    required = true,
    hint = $bindable(),
  }: {
    expires?: string;
    required?: boolean;
    hint?: MonthHint;
  } = $props();
  let selected = $state(0);
  function local(v: string) {
    if (!v) return "";
    const d = new Date(+v);
    return new Date(+d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }
</script>

<div class="deadline">
  {#if hint}
    {@const days = daysInMonth(hint)}
    {@const past = new Date(hint.year, hint.month, 1).getTime() <= Date.now()}
    <div class="month-heading">
      <b><Clock aria-hidden="true" /> {monthLabel(hint)}</b>
      <button
        class="link"
        type="button"
        aria-label="Change best-before month"
        onclick={() => {
          hint = undefined;
          expires = "";
        }}
      >
        Change
      </button>
    </div>
    {#if past}
      <small role="alert">This month has passed. Choose a future date.</small>
    {:else}
      <div class="parts">
        <label>
          Day
          <select required bind:value={hint.day}>
            <option value="" disabled>Day</option>
            {#each Array(days) as _, i}
              <option
                value={String(i + 1)}
                disabled={new Date(hint.year, hint.month - 1, i + 2).getTime() <= Date.now()}
              >
                {i + 1}
              </option>
            {/each}
          </select>
        </label>
        <label>Time<Input type="time" required bind:value={hint.time} /></label>
      </div>
      {#if hint.day && hint.time && !(+expiryTime(hint) > Date.now())}
        <small role="alert">Choose a valid future time.</small>
      {/if}
    {/if}
  {:else}
    <label>
      <Clock aria-hidden="true" /> Best before
      <Input
        type="datetime-local"
        {required}
        min={required ? local(String(Date.now() + 60000)) : undefined}
        value={local(expires)}
        onchange={(e) => {
          selected = 0;
          expires = e.currentTarget.value ? String(Date.parse(e.currentTarget.value)) : "";
        }}
      />
    </label>
    <div class="choices" role="group" aria-label="Time from now">
      {#each [30, 60, 120] as minutes}
        <button
          type="button"
          aria-pressed={selected === minutes}
          onclick={() => {
            selected = minutes;
            expires = String(Math.floor(Date.now() / 60000 + minutes) * 60000);
          }}
        >
          +{minutes === 30 ? "30 min" : minutes / 60 + " hr"}
        </button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .month-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 0.5rem;
  }
  .month-heading button {
    min-height: 40px;
    font-size: 0.9rem;
  }
  .parts {
    display: grid;
    grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
    gap: 0.65rem;
  }
  .parts select,
  .parts :global(input) {
    padding-inline: 0.55rem;
    margin: 0;
  }
  small {
    display: block;
    margin-top: 0.4rem;
  }
</style>

<script lang="ts">
  import Input from "./input.svelte";
  import Eye from "@lucide/svelte/icons/eye";
  import EyeOff from "@lucide/svelte/icons/eye-off";
  let {
    name,
    label,
    login = false,
    value = $bindable(""),
  }: { name: string; label: string; login?: boolean; value?: string } = $props();
  let show = $state(false);
</script>

<div>
  <label for={name}>{label}</label>
  <div class="relative">
    <Input
      id={name}
      {name}
      required
      type={show ? "text" : "password"}
      autocomplete={login ? "current-password" : "new-password"}
      bind:value
      style="padding-right:3.6rem"
    />
    <button
      type="button"
      class="reveal"
      aria-label={(show ? "Hide " : "Show ") + label}
      onclick={() => (show = !show)}
    >
      {#if show}<EyeOff />{:else}<Eye />{/if}
    </button>
  </div>
</div>

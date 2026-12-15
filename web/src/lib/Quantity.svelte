<script lang="ts">
  import Input from "./input.svelte";
  import Minus from "@lucide/svelte/icons/minus";
  import Plus from "@lucide/svelte/icons/plus";
  let { value = $bindable("") }: { value?: string } = $props();
  function adjust(delta: number) {
    const match = value.trim().match(/^(\d+(?:\.\d+)?)(.*)$/);
    if (!match && value.trim()) return;
    value = String(Math.max(1, Number(match?.[1] || 0) + delta)) + (match?.[2] || " servings");
  }
</script>

<div class="quantity">
  <label>Quantity<Input name="qty" required bind:value placeholder="20 servings" /></label>
  <div>
    <button
      type="button"
      aria-label="Decrease quantity"
      disabled={!(parseInt(value) > 1)}
      onclick={() => adjust(-1)}
    >
      <Minus />
    </button>
    <button type="button" aria-label="Increase quantity" onclick={() => adjust(1)}><Plus /></button>
  </div>
</div>

<script lang="ts">
  import {setContext} from "svelte";
  setContext("assistant", new Map());
  import { page } from "$app/state";
  let { children } = $props();
</script>

{#key page.url.href}{@render children()}{/key}

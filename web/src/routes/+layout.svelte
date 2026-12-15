<script lang="ts">
  import { setContext } from "svelte";
  import { onNavigate } from "$app/navigation";
  import { page } from "$app/state";

  setContext("assistant", new Map());
  let { children } = $props();

  // Capture the old page only once SvelteKit has the next page ready.
  onNavigate((navigation) => {
    if (
      !document.startViewTransition ||
      navigation.willUnload ||
      navigation.from?.url.pathname === navigation.to?.url.pathname ||
      matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      return;

    return new Promise<void>((resume) => {
      const transition = document.startViewTransition(async () => {
        resume();
        await navigation.complete;
      });
      // Avoid holding the old page on screen if Chromium stalls during capture.
      // A resize or another navigation can also invalidate the snapshot.
      const timeout = setTimeout(() => transition.skipTransition(), 500);
      transition.ready.then(
        () => clearTimeout(timeout),
        (error) => {
          clearTimeout(timeout);
          if (!["AbortError", "InvalidStateError", "TimeoutError"].includes(error.name)) throw error;
        }
      );
      // Navigation must still proceed if the tab becomes hidden during capture.
      transition.finished.then(resume, resume);
    });
  });
</script>

{#key page.url.href}{@render children()}{/key}

<script lang="ts">
  import embla from "embla-carousel-svelte";
  import type { EmblaCarouselType } from "embla-carousel";
  import Left from "@lucide/svelte/icons/chevron-left";
  import Right from "@lucide/svelte/icons/chevron-right";
  import type { Snippet } from "svelte";
  let { ids, card }: { ids: number[]; card: Snippet<[number]> } = $props();
  let api = $state.raw<EmblaCarouselType>(),
    index = $state(0);
  function navigate(node: HTMLElement) {
    function arrows(event: KeyboardEvent) {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key === "ArrowLeft") api?.scrollPrev();
      else if (event.key === "ArrowRight") api?.scrollNext();
      else return;
      event.preventDefault();
    }
    node.addEventListener("keydown", arrows);
    return { destroy: () => node.removeEventListener("keydown", arrows) };
  }
  function init(e: CustomEvent<EmblaCarouselType>) {
    api = e.detail;
    api.on("select", (x) => (index = x.selectedScrollSnap()));
  }
</script>

<section use:navigate aria-label="Matching listings" aria-roledescription="carousel">
  <div
    class="clip"
    use:embla={{
      options: {
        align: "start",
        watchFocus: true,
        breakpoints: { "(prefers-reduced-motion: reduce)": { duration: 0 } },
      },
      plugins: [],
    }}
    onemblaInit={init}
  >
    <div class="track">
      {#each ids as id (id)}<div class:single={ids.length === 1} class="slide">
          {@render card(id)}
        </div>{/each}
    </div>
  </div>
  {#if ids.length > 1}<div class="arrows">
      <button aria-label="Previous listing" disabled={!index} onclick={() => api?.scrollPrev()}>
        <Left />
      </button><small>{index + 1} / {ids.length}</small><button
        aria-label="Next listing"
        disabled={index === ids.length - 1}
        onclick={() => api?.scrollNext()}
      >
        <Right />
      </button>
    </div>{/if}
</section>

<style>
  section,
  .clip {
    min-width: 0;
    max-width: 100%;
  }
  .clip {
    overflow: hidden;
  }
  .track {
    display: flex;
    gap: 10px;
    touch-action: pan-y pinch-zoom;
  }
  .slide {
    min-width: 0;
    flex: 0 0 85%;
  }
  .single {
    flex-basis: 100%;
  }
  .arrows {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 8px;
  }
  button {
    background: #f0f3f2;
    border-radius: 50%;
    width: 34px;
    height: 34px;
  }
</style>

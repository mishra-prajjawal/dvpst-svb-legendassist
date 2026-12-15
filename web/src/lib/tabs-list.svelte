<script lang="ts" module>
  import { tv, type VariantProps } from "tailwind-variants";

  export const tabsListVariants = tv({
    base: "cn-tabs-list group/tabs-list inline-flex w-fit items-center justify-center text-muted-foreground group-data-vertical/tabs:h-fit group-data-vertical/tabs:flex-col",
    variants: {
      variant: {
        default: "cn-tabs-list-variant-default bg-muted",
        line: "cn-tabs-list-variant-line gap-1 bg-transparent",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  });

  export type TabsListVariant = VariantProps<typeof tabsListVariants>["variant"];
</script>

<script lang="ts">
  import { Tabs as TabsPrimitive } from "bits-ui";
  import { cn } from "$lib/utils.js";

  let {
    ref = $bindable(null),
    variant = "default",
    class: className,
    ...restProps
  }: TabsPrimitive.ListProps & {
    variant?: TabsListVariant;
  } = $props();
</script>

<TabsPrimitive.List
  bind:ref
  data-slot="tabs-list"
  data-variant={variant}
  class={cn(tabsListVariants({ variant }), className)}
  {...restProps}
/>

<style>
  :global([data-slot="tabs-list"]) {
    position: relative;
    --count: 2;
    --index: 0;
  }
  :global([data-slot="tabs-list"]:has(> :nth-child(3))) {
    --count: 3;
  }
  :global([data-slot="tabs-list"]:has(> :nth-child(2)[data-state="active"])) {
    --index: 1;
  }
  :global([data-slot="tabs-list"]:has(> :nth-child(3)[data-state="active"])) {
    --index: 2;
  }
  :global([data-slot="tabs-list"] > [data-slot="tabs-trigger"]) {
    min-width: 0;
    position: relative;
  }
  :global([data-slot="tabs-list"]::before) {
    content: "";
    position: absolute;
    inset: 0.3rem auto 0.3rem 0.3rem;
    width: calc((100% - 0.6rem + 0.25rem) / var(--count) - 0.25rem);
    transform: translateX(calc(var(--index) * (100% + 0.25rem)));
    border-radius: 0.86rem;
    background: white;
    box-shadow: 0 2px 7px #17382214;
    pointer-events: none;
  }
  @media (prefers-reduced-motion: no-preference) {
    :global([data-slot="tabs-list"]::before) {
      transition: transform 275ms var(--ease-smooth);
    }
  }
</style>

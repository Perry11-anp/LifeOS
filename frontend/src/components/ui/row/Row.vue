<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'

defineOptions({ inheritAttrs: false })
withDefaults(defineProps<{
  title: string
  /** Opens a page or a record; the whole row then answers. */
  to?: RouteLocationRaw
  /** The record being looked at. */
  current?: boolean
  done?: boolean
  /** The link shows what belongs to the row below it. */
  expanded?: boolean
}>(), { expanded: undefined })
</script>

<!-- One record in a list: #leading, the title with #meta below (a dot between its parts), #trailing, and #actions that wait for the pointer.
     Its highlight stops 12px from the panel's edge, with a corner concentric to the panel's. -->
<template>
  <li
    v-bind="$attrs" :aria-current="current || undefined"
    class="group/row relative -mx-(--row-bleed) grid grid-cols-[auto_minmax(0,1fr)_auto_auto] items-center rounded-row px-(--row-bleed) py-1 transition-colors duration-(--duration-fast) has-[a[data-row-link]]:hover:bg-accent aria-[current]:bg-primary-soft"
  >
    <span v-if="$slots.leading" class="col-start-1 mr-2 grid self-start pt-1"><slot name="leading" /></span>
    <div class="col-start-2 min-w-0 py-0.5">
      <p class="text-body leading-4 font-medium wrap-anywhere transition-colors" :class="{ 'text-muted-foreground line-through decoration-faint-foreground': done }">
        <RouterLink v-if="to" :to="to" data-row-link :aria-expanded="expanded" class="focus-visible:outline-none after:absolute after:inset-0 after:rounded-row focus-visible:after:outline-2 focus-visible:after:outline-ring">{{ title }}</RouterLink>
        <template v-else>{{ title }}</template>
      </p>
      <!-- Every part brings the dot before it. The ones at the start of a line hang over the edge, where they are cut off. -->
      <div v-if="$slots.meta" class="text-caption text-muted-foreground [clip-path:inset(-6px_-6px_-6px_-4px)]">
        <div class="-ml-2 flex flex-wrap items-center *:before:inline-block *:before:w-2 *:before:text-center *:before:content-['·']"><slot name="meta" /></div>
      </div>
    </div>
    <div v-if="$slots.trailing" class="relative z-1 col-start-3 ml-2 flex items-center gap-1"><slot name="trailing" /></div>
    <div v-if="$slots.actions" class="relative z-1 col-start-4 ml-1"><slot name="actions" /></div>
    <div v-if="$slots.default" class="relative z-1 col-start-2 -col-end-1 grid gap-1 pt-1 pb-0.5"><slot /></div>
  </li>
</template>

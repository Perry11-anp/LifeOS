<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
import { Button } from '@/components/ui/button'
import { isCompact } from '@/composables/media'

defineProps<{
  /** A record is chosen in the address. */
  open: boolean
  /** Where the list alone is, and what it is called. */
  back: RouteLocationRaw
  backLabel: string
  /** One level deeper: the way back is there on wide screens too. */
  nested?: boolean
}>()
</script>

<!-- A list and the chosen record: side by side with room for both, one after the other on narrow screens. -->
<template>
  <div class="grid items-start gap-4 max-md:gap-3 lg:grid-cols-[minmax(0,282px)_minmax(0,1fr)]">
    <div v-if="!isCompact || !open" class="grid gap-4 max-md:gap-3 lg:sticky lg:top-[calc(var(--header-height)+var(--safe-top)+24px)]"><slot name="list" /></div>
    <div v-if="!isCompact || open" class="grid min-w-0 gap-4 max-md:gap-3">
      <div v-if="isCompact || nested" class="-my-1 -ml-2"><Button variant="ghost" size="sm" icon="chevronLeft" :to="back">{{ backLabel }}</Button></div>
      <slot />
    </div>
  </div>
</template>

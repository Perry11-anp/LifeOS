<script setup lang="ts">
import { Icon } from '../icon'

defineProps<{ title: string; note?: string }>()
</script>

<!-- Details that are looked at now and then. -->
<template>
  <details class="group/disclosure">
    <summary class="focus-ring -mx-1 flex min-h-(--control-sm) list-none items-center gap-1 rounded-full px-1 font-medium transition-colors hover:bg-accent [&::-webkit-details-marker]:hidden">
      <Icon name="chevronRight" class="text-faint-foreground transition-[rotate] duration-(--duration) group-open/disclosure:rotate-90" />
      {{ title }}<span v-if="note" class="text-caption font-normal text-muted-foreground">{{ note }}</span>
    </summary>
    <div class="grid gap-2 pt-1"><slot /></div>
  </details>
</template>

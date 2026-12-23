<script setup lang="ts">
import { Icon } from '../icon'
import type { IconName } from '../icon'

defineProps<{ title: string; description?: string; icon?: IconName; size?: 'sm' | 'lg' }>()
</script>

<!-- Nothing here yet, and what to do about it (the slot). `sm` is one quiet line inside a section. -->
<template>
  <div v-if="size === 'sm'" class="flex min-h-7 flex-wrap items-center gap-x-2 gap-y-1 text-body text-muted-foreground">
    <p>{{ title }}</p><slot />
  </div>
  <div v-else class="grid justify-items-center gap-2 px-3 py-6 text-center" :class="{ 'py-12': size === 'lg' }">
    <span v-if="icon" class="grid size-9 place-items-center rounded-full bg-accent text-muted-foreground"><Icon :name="icon" :size="24" /></span>
    <div class="grid max-w-60 gap-0.5">
      <p class="font-semibold">{{ title }}</p>
      <p v-if="description" class="text-muted-foreground">{{ description }}</p>
    </div>
    <div v-if="$slots.default" class="mt-1 flex flex-wrap justify-center gap-2"><slot /></div>
  </div>
</template>

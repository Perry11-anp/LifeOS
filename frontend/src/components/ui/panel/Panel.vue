<script setup lang="ts">
import { useId } from 'vue'

withDefaults(defineProps<{ title?: string; /** Beside the title: a count, a state. */ note?: string; as?: string }>(), { as: 'section' })
const id = useId()
</script>

<!-- The white card that holds a section. Its corner is the control corner plus its padding. -->
<template>
  <component :is="as" class="grid min-w-0 content-start gap-3 rounded-panel border border-(--panel-edge) bg-card p-(--panel-padding) shadow-panel" :aria-labelledby="title ? id : undefined">
    <header v-if="title || $slots.actions" class="flex min-h-6 flex-wrap items-center gap-x-2 gap-y-1">
      <h2 v-if="title" class="min-w-0 flex-[1_1_144px] text-heading wrap-anywhere" tabindex="-1"><span :id="id">{{ title }}</span>{{ ' ' }}<span v-if="note" class="text-caption font-normal tracking-normal text-muted-foreground tabular-nums">{{ note }}</span></h2>
      <!-- A long title wraps beside the actions; they only move below it when they would leave it less than 144px. -->
      <div v-if="$slots.actions" class="ml-auto flex flex-wrap items-center gap-1"><slot name="actions" /></div>
    </header>
    <slot />
  </component>
</template>

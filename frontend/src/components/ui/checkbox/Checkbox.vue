<script setup lang="ts">
import { useField } from '../field'

// Fallthrough attributes and listeners (`@click` to take over the tick) go to the native checkbox.
defineOptions({ inheritAttrs: false })
defineProps<{ label?: string; disabled?: boolean }>()
const model = defineModel<boolean>()
const field = useField()
</script>

<!-- A native checkbox with our drawing. `label` puts text beside it; without one, give it an aria-label. It always stands
     in a <label>, so a finger anywhere in the area around it ticks it. -->
<template>
  <label class="inline-flex min-w-0 items-center gap-2 text-body" :class="{ 'min-h-(--control)': label }">
    <span class="hit-area grid size-4 shrink-0 place-items-center">
      <input
        :id="field?.id" v-bind="$attrs" v-model="model" type="checkbox" :disabled="disabled"
        class="peer col-start-1 row-start-1 z-1 size-4 appearance-none rounded-full border border-control-border bg-field transition-[background-color,border-color,scale] duration-(--duration-fast) hover:not-disabled:border-primary-ink checked:border-transparent checked:glass-primary active:not-disabled:scale-90 disabled:cursor-not-allowed disabled:opacity-50"
      />
      <svg
        viewBox="0 0 24 24" aria-hidden="true"
        class="pointer-events-none z-2 col-start-1 row-start-1 size-4 fill-none stroke-primary-foreground stroke-2 [stroke-dasharray:14] [stroke-dashoffset:14] transition-[stroke-dashoffset] duration-(--duration-fast) ease-out peer-checked:[stroke-dashoffset:0]"
        stroke-linecap="round" stroke-linejoin="round"
      ><path d="M7.5 12.5l3 3 6-6.5" /></svg>
    </span>
    <span v-if="label" class="min-w-0">{{ label }}</span>
  </label>
</template>

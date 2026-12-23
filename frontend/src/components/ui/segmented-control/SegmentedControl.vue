<script setup lang="ts" generic="T extends string | number">
import { computed, useId } from 'vue'

const props = defineProps<{ label: string; options: readonly { value: T; label: string }[] }>()
const model = defineModel<T>({ required: true })
const name = useId()
const index = computed(() => props.options.findIndex((option) => option.value === model.value))
</script>

<!-- A few short, exclusive choices. Native radios give arrow keys and form semantics; one glass thumb slides under them.
     Track 42 (48 for fingers) = 6 inset + thumb + 6 inset, so both pills are concentric. -->
<template>
  <div
    class="relative inline-grid h-(--control) max-w-full auto-cols-fr grid-flow-col rounded-full bg-track p-1" role="radiogroup" :aria-label="label"
  >
    <span
      v-if="index !== -1" aria-hidden="true"
      class="glass absolute inset-y-1 left-1 rounded-full bg-field transition-[translate] duration-(--duration-pop) ease-glide"
      :style="{ width: `calc((100% - 2 * var(--unit)) / ${options.length})`, translate: `${index * 100}% 0` }"
    ></span>
    <label
      v-for="option in options" :key="option.value"
      class="relative grid min-w-8 cursor-pointer place-items-center rounded-full px-2 text-caption font-medium whitespace-nowrap text-muted-foreground transition-colors hover:text-foreground has-checked:text-foreground has-focus-visible:outline-2 has-focus-visible:outline-ring"
    >
      <input v-model="model" class="absolute inset-0 -my-1 cursor-pointer opacity-0" type="radio" :name="name" :value="option.value" />
      {{ option.label }}
    </label>
  </div>
</template>

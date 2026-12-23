<script setup lang="ts">
import { SwitchRoot, SwitchThumb } from 'reka-ui'

defineProps<{ label: string; disabled?: boolean }>()
const model = defineModel<boolean>({ required: true })
</script>

<!-- A setting that applies at once. Inside a form that is saved with a button, use a Checkbox. -->
<template>
  <SwitchRoot
    v-model="model" :aria-label="label" :disabled="disabled"
    class="hit-area focus-ring inline-flex h-5 w-8 shrink-0 items-center rounded-full bg-track p-0.5 transition-colors duration-(--duration) data-[state=checked]:bg-primary disabled:cursor-not-allowed disabled:opacity-50"
  >
    <SwitchThumb class="block size-4 rounded-full bg-inverse-foreground shadow-control transition-[translate] duration-(--duration) ease-spring data-[state=checked]:translate-x-3" />
  </SwitchRoot>
</template>

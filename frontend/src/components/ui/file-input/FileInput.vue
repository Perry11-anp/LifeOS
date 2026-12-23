<script setup lang="ts">
import { ref } from 'vue'
import { useField } from '../field'
import { Icon } from '../icon'
import type { IconName } from '../icon'

defineProps<{ accept: string; label: string; icon?: IconName; disabled?: boolean }>()
const model = defineModel<File | undefined>()
const field = useField()
const element = ref<HTMLInputElement>()

function choose(event: Event) {
  model.value = (event.target as HTMLInputElement).files?.[0]
}

/** Lets the same file be chosen again. */
function reset() {
  if (element.value) element.value.value = ''
  model.value = undefined
}
defineExpose({ reset })
</script>

<!-- The native file field under a drop target of our own: a file can be dropped on it as well. -->
<template>
  <span
    class="relative flex min-h-(--control-lg) items-center justify-center gap-1 rounded-control border border-dashed border-control-border bg-field px-2 text-muted-foreground transition-colors hover:border-primary-ink hover:text-foreground has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring"
    :class="{ 'opacity-50': disabled }"
  >
    <Icon :name="icon ?? 'upload'" />
    <span class="min-w-0 truncate">{{ model?.name ?? label }}</span>
    <input :id="field?.id" ref="element" type="file" :accept="accept" :disabled="disabled" :aria-label="field ? undefined : label" class="absolute inset-0 cursor-pointer opacity-0" @change="choose" />
  </span>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { useField } from '../field'
import { controlClass } from './variants'

const props = defineProps<{ type?: string; size?: 'md' | 'lg'; class?: HTMLAttributes['class'] }>()
// A number field holds a number, or '' while it is empty.
const model = defineModel<string | number | null>()
const field = useField()
const element = ref<HTMLInputElement>()
const value = computed(() => model.value ?? '')

function update(event: Event) {
  const input = event.target as HTMLInputElement
  model.value = props.type === 'number' ? (Number.isNaN(input.valueAsNumber) ? '' : input.valueAsNumber) : input.value
}

defineExpose({ focus: () => element.value?.focus(), select: () => element.value?.select() })
</script>

<template>
  <input
    :id="field?.id" ref="element" :type="type ?? 'text'" :value="value" autocomplete="off"
    :class="cn(controlClass, size === 'lg' ? 'h-(--control-lg) px-3' : 'h-(--control) px-2', $props.class)"
    :aria-describedby="field?.describedBy.value" :aria-invalid="field?.invalid.value || undefined" @input="update"
  />
</template>

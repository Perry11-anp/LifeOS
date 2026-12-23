<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { useField } from '../field'
import { controlClass } from './variants'

defineProps<{ class?: HTMLAttributes['class'] }>()
const model = defineModel<string | null>()
const field = useField()
</script>

<!-- Grows with its text where the browser can (field-sizing), up to about ten lines. -->
<template>
  <textarea
    :id="field?.id" v-model="model" :class="cn(controlClass, 'field-sizing-content max-h-40 min-h-(--control) resize-none p-2', $props.class)"
    :aria-describedby="field?.describedBy.value" :aria-invalid="field?.invalid.value || undefined"
  ></textarea>
</template>

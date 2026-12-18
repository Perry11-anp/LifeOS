<script setup lang="ts">
import { computed } from 'vue'
import { icons } from '../icons'
import type { IconName } from '../icons'

const props = withDefaults(defineProps<{ name: IconName; size?: number }>(), { size: 18 })
// The icons already draw in currentColor. A color option would add a style attribute, which the content security
// policy blocks.
const markup = computed(() => icons[props.name].toSvg({
  size: props.size,
  strokeWidth: 1.5,
  attrs: { 'aria-hidden': 'true', focusable: 'false' },
}))
</script>

<template>
  <span class="app-icon" aria-hidden="true" v-html="markup"></span>
</template>

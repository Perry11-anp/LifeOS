<script setup lang="ts">
import { computed } from 'vue'
import { icons } from '../icons'
import type { IconName } from '../icons'

const props = withDefaults(defineProps<{ name: IconName; size?: number }>(), { size: 18 })
const markup = computed(() => icons[props.name].toSvg({
  size: props.size,
  strokeWidth: 1.5,
  color: 'currentColor',
  attrs: { 'aria-hidden': 'true', focusable: 'false' },
}))
</script>

<template>
  <span class="app-icon" aria-hidden="true" v-html="markup"></span>
</template>

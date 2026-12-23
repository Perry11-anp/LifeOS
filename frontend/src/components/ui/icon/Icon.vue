<script setup lang="ts">
import { icons } from './icons'
import type { IconName } from './icons'

// `lively` icons play their Kubai motion while the control around them is hovered or focused.
withDefaults(defineProps<{ name: IconName; size?: number; filled?: boolean; lively?: boolean }>(), { size: 18 })
</script>

<!-- Drawn on a 24 grid: the stroke is scaled so that it is always 1.5px on screen. -->
<template>
  <component
    :is="icons[name]" class="shrink-0" :size="size" :stroke-width="36 / size" :variant="filled ? 'fill' : 'outline'"
    :trigger="lively ? 'auto' : 'none'" :data-icon="name"
  />
</template>

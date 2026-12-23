<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ label: string; value: number; max: number; /** Read out instead of a percentage. */ text?: string }>()
const share = computed(() => props.max > 0 ? Math.min(1, Math.max(0, props.value / props.max)) : 0)
</script>

<template>
  <div
    class="h-1 overflow-hidden rounded-full bg-track" role="progressbar" :aria-label="label" :aria-valuenow="value" aria-valuemin="0" :aria-valuemax="Math.max(max, 1)" :aria-valuetext="text"
  >
    <div class="h-full origin-left rounded-full bg-primary-ink transition-[translate] duration-(--duration-slow) ease-glide" :style="{ translate: `${(share - 1) * 100}%` }"></div>
  </div>
</template>

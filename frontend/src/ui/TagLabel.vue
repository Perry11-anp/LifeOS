<script lang="ts">
export type TagColor = 'gray' | 'brown' | 'orange' | 'yellow' | 'green' | 'blue' | 'purple' | 'pink' | 'red'
</script>

<script setup lang="ts">
// A colored tag; its text always says what the color means.
defineProps<{ color: TagColor }>()
</script>

<template>
  <span class="tag" :style="{ background: `var(--tag-${color}-surface)`, color: `var(--tag-${color}-ink)` }"><slot /></span>
</template>

<style scoped>
.tag {
  display: inline-block;
  max-width: 100%;
  padding: 0 6px;
  border-radius: var(--radius-control);
  font-size: var(--text-small);
  font-weight: 400;
  line-height: 1.5;
  overflow-wrap: anywhere;
}
</style>

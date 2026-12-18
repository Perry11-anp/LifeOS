<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { formatDate } from '../format'
import TagLabel from '../ui/TagLabel.vue'
import { fieldValue } from './collection'
import type { Choice, Field, Progress, Row } from './collection'

// A field shown read-only in a view: dates spelled out, options as colored tags with their text, progress as a
// bar with its count, related records by name.
const props = defineProps<{ field: Field; row: Row }>()
const value = computed(() => fieldValue(props.field, props.row))
const option = computed(() => props.field.options?.find((item) => item.value === value.value))
const progress = computed(() => props.field.type === 'progress' ? value.value as Progress : undefined)
const links = computed(() => props.field.type === 'links'
  ? value.value as Choice[]
  : props.field.choices?.(props.row).filter((choice) => choice.value === value.value))
</script>

<template>
  <TagLabel v-if="option" :color="option.color">{{ option.label }}</TagLabel>
  <span v-else-if="progress" class="field-progress">
    <progress
      :value="progress.completed" :max="Math.max(progress.total, 1)" :aria-label="`${row.title}的${field.label}进度`"
      :aria-valuetext="progress.text ?? `已完成 ${progress.completed} / ${progress.total} ${progress.unit}`"
    ></progress>
    <span>{{ progress.text ?? `${progress.completed}/${progress.total}` }}</span>
  </span>
  <span v-else-if="links" class="field-links">
    <template v-for="link in links" :key="link.value">
      <RouterLink v-if="link.to" :to="link.to">{{ link.label }}</RouterLink>
      <span v-else>{{ link.label }}</span>
    </template>
  </span>
  <time v-else-if="field.type === 'date' && value" :datetime="String(value)">{{ formatDate(String(value)) }}</time>
  <span v-else-if="value" class="field-text">{{ value }}</span>
</template>

<style scoped>
.field-progress {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  font-variant-numeric: tabular-nums;
}

/* The bar itself comes from the shared progress style, which keeps the native bar in forced-colors mode. */
.field-progress progress {
  width: 64px;
}

@media (forced-colors: none) {
  .field-progress progress {
    height: 4px;
  }
}

.field-links {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 0 var(--space-3);
}

.field-links a {
  position: relative;
  z-index: 1;
  color: inherit;
  text-decoration: underline;
  text-decoration-color: var(--line-strong);
  text-underline-offset: 3px;
}

time {
  font-variant-numeric: tabular-nums;
}

.field-text,
.field-links {
  overflow-wrap: anywhere;
}
</style>

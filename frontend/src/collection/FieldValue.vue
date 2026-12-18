<script setup lang="ts">
import { computed } from 'vue'
import { formatDate } from '../format'
import TagLabel from '../ui/TagLabel.vue'
import { fieldValue } from './collection'
import type { Field, Progress, Row } from './collection'

// A field shown read-only in a view: dates spelled out, options as colored tags with their text, progress as a
// bar with its count.
const props = defineProps<{ field: Field; row: Row }>()
const value = computed(() => fieldValue(props.field, props.row))
const option = computed(() => props.field.options?.find((item) => item.value === value.value))
const progress = computed(() => props.field.type === 'progress' ? value.value as Progress : undefined)
</script>

<template>
  <TagLabel v-if="option" :color="option.color">{{ option.label }}</TagLabel>
  <span v-else-if="progress" class="field-progress">
    <progress
      :value="progress.completed" :max="Math.max(progress.total, 1)" :aria-label="`${row.title}的${field.label}进度`"
      :aria-valuetext="`已完成 ${progress.completed} / ${progress.total} ${progress.unit}`"
    ></progress>
    <span>{{ progress.completed }}/{{ progress.total }}</span>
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

time {
  font-variant-numeric: tabular-nums;
}

.field-text {
  overflow-wrap: anywhere;
}
</style>

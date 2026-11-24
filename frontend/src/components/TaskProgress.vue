<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  label: string
  completed: number
  total: number
  unit?: string
  empty?: string
}>(), { unit: '项' })

const summary = computed(() => props.total === 0 && props.empty
  ? props.empty
  : `已完成 ${props.completed} / ${props.total} ${props.unit}`)
</script>

<template>
  <div class="task-progress">
    <div class="task-progress-labels">
      <span class="task-progress-title">{{ label }}</span>
      <span>{{ summary }}</span>
    </div>
    <progress :aria-label="label" :aria-valuetext="summary" :value="completed" :max="Math.max(total, 1)"></progress>
  </div>
</template>

<style scoped>
.task-progress {
  display: grid;
  gap: 4px;
  min-width: 0;
  margin-block: 8px;
}

.task-progress-labels {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 2px 10px;
  color: var(--muted);
  font-size: 0.85rem;
  overflow-wrap: anywhere;
}

.task-progress-title {
  color: var(--green);
  font-weight: 600;
}

progress {
  display: block;
  width: 100%;
  height: 14px;
  accent-color: var(--green);
}
</style>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  label: string
  completed: number
  total: number
  unit?: string
  empty?: string
  variant?: 'bar' | 'ring'
}>(), { unit: '项' })

const summary = computed(() => props.total === 0 && props.empty
  ? props.empty
  : `已完成 ${props.completed} / ${props.total} ${props.unit}`)
const percentage = computed(() => props.total ? Math.round(props.completed / props.total * 100) : 0)
</script>

<template>
  <div v-if="variant === 'ring'" class="task-progress-ring">
    <div>
      <p class="task-progress-title">{{ label }}</p>
      <p v-if="total" class="task-progress-count">{{ completed }} <span>/ {{ total }} {{ unit }}</span></p>
      <p v-else class="task-progress-empty">{{ summary }}</p>
    </div>
    <div v-if="total" class="task-progress-dial" aria-hidden="true" :style="{ '--task-fill': percentage + '%' }">
      <span>{{ percentage }}%</span>
    </div>
    <progress class="sr-only" :aria-label="label" :aria-valuetext="summary" :value="completed" :max="Math.max(total, 1)"></progress>
  </div>
  <div v-else class="task-progress">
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
  gap: 8px;
  min-width: 0;
  margin-block: 8px;
}

.task-progress-labels {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 4px 12px;
  color: var(--muted);
  font-size: var(--text-caption);
  font-variant-numeric: tabular-nums;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.task-progress-title {
  color: var(--ink);
  font-weight: 600;
}

.task-progress-ring {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  min-width: 0;
  font-variant-numeric: tabular-nums;
}

.task-progress-ring .task-progress-title {
  font-size: var(--text-small);
}

.task-progress-count {
  margin-top: 2px;
  font-size: clamp(30px, 4vw, 38px);
  font-weight: 700;
  letter-spacing: -0.04em;
  line-height: 1.2;
}

.task-progress-count span {
  color: var(--muted);
  font-size: 16px;
  font-weight: 600;
  letter-spacing: normal;
}

.task-progress-empty {
  margin-top: 8px;
  color: var(--muted);
  font-size: var(--text-small);
  line-height: 1.5;
}

.task-progress-dial {
  display: grid;
  flex: none;
  place-items: center;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: conic-gradient(var(--accent-ink) var(--task-fill), var(--line) 0);
}

.task-progress-dial span {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: var(--surface-subtle);
  color: var(--accent-ink);
  font-size: var(--text-caption);
  font-weight: 700;
}

@media (forced-colors: active) {
  .task-progress-dial {
    border: 1px solid CanvasText;
  }
}

.task-progress progress {
  display: block;
  width: 100%;
  height: 6px;
  accent-color: var(--accent-ink);
}

@media (forced-colors: none) {
  .task-progress progress {
    appearance: none;
    overflow: hidden;
    border: 0;
    border-radius: 999px;
    background: var(--line);
    color: var(--accent-ink);
  }

  progress::-webkit-progress-bar {
    background: transparent;
  }

  progress::-webkit-progress-value {
    border-radius: 999px;
    background: var(--tint-sheen), currentColor;
  }

  progress::-moz-progress-bar {
    border-radius: 999px;
    background: var(--tint-sheen), currentColor;
  }
}
</style>

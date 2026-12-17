<script setup lang="ts">
import { computed, ref } from 'vue'
import { money, monthNumber } from '../wealth'

const props = defineProps<{ points: { month: string; netWorth: number }[] }>()
const active = ref<number>()

const HEIGHT = 48
const PAD = 6

// The line spans the first to the last confirmed month; months keep their calendar spacing so a gap stays visible.
const plotted = computed(() => {
  const values = props.points.map((point) => point.netWorth)
  const low = Math.min(...values)
  const high = Math.max(...values)
  const first = monthNumber(props.points[0]!.month)
  const span = Math.max(monthNumber(props.points[props.points.length - 1]!.month) - first, 1)
  return props.points.map((point) => ({
    ...point,
    x: (monthNumber(point.month) - first) / span * 100,
    y: high === low ? HEIGHT / 2 : PAD + (high - point.netWorth) / (high - low) * (HEIGHT - PAD * 2),
  }))
})
const path = computed(() => plotted.value.map(({ x, y }, index) => `${index ? 'L' : 'M'}${x} ${y}`).join(' '))
const summary = computed(() => {
  const first = props.points[0]
  const last = props.points[props.points.length - 1]
  if (!first || !last) return ''
  return `净资产趋势：${monthNumber(first.month)} 月 ${money(first.netWorth)}，${monthNumber(last.month)} 月 ${money(last.netWorth)}`
})

function track(event: PointerEvent) {
  const bounds = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const position = (event.clientX - bounds.left) / bounds.width * 100
  let nearest = 0
  plotted.value.forEach((point, index) => {
    if (Math.abs(point.x - position) < Math.abs(plotted.value[nearest]!.x - position)) nearest = index
  })
  active.value = nearest
}
</script>

<template>
  <div
    v-if="points.length >= 2" class="net-worth-trend" role="img" :aria-label="summary"
    @pointermove="track" @pointerleave="active = undefined"
  >
    <svg :viewBox="`0 0 100 ${HEIGHT}`" preserveAspectRatio="none" aria-hidden="true">
      <path :d="path" />
    </svg>
    <span
      v-for="(point, index) in plotted" :key="point.month" class="net-worth-dot"
      :class="{ 'is-latest': index === plotted.length - 1, 'is-active': index === active }"
      :style="{ left: `${point.x}%`, top: `${point.y}px` }" aria-hidden="true"
    />
    <div
      v-if="active !== undefined" class="net-worth-tooltip" aria-hidden="true"
      :style="{
        left: `${plotted[active]!.x}%`,
        transform: `translateX(${plotted[active]!.x < 15 ? '0' : plotted[active]!.x > 85 ? '-100%' : '-50%'})`,
      }"
    >
      {{ monthNumber(plotted[active]!.month) }} 月 · {{ money(plotted[active]!.netWorth) }}
    </div>
  </div>
</template>

<style scoped>
.net-worth-trend {
  position: relative;
  height: 48px;
  margin-top: var(--space-3);
  margin-inline: 4px;
  cursor: crosshair;
}

svg {
  display: block;
  width: 100%;
  height: 100%;
  overflow: visible;
}

path {
  fill: none;
  stroke: var(--line-strong);
  stroke-width: 2;
  stroke-linejoin: round;
  vector-effect: non-scaling-stroke;
}

.net-worth-dot {
  position: absolute;
  width: 8px;
  height: 8px;
  border: 2px solid var(--surface);
  border-radius: 50%;
  background: var(--muted);
  transform: translate(-50%, -50%);
}

.net-worth-dot.is-latest,
.net-worth-dot.is-active {
  width: 10px;
  height: 10px;
  background: var(--accent);
}

.net-worth-tooltip {
  position: absolute;
  bottom: calc(100% + var(--space-1));
  padding: var(--space-1) var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-control);
  background: var(--surface);
  box-shadow: var(--shadow-float);
  color: var(--ink);
  font-size: var(--text-caption);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  pointer-events: none;
}
</style>

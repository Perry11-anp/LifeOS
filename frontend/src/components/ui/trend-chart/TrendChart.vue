<script setup lang="ts">
import { computed, ref } from 'vue'
import type { TrendPoint } from './types'

const props = defineProps<{
  label: string
  /** From the earliest to the latest. */
  points: readonly TrendPoint[]
  formatValue: (value: number) => string
  formatDate: (date: string) => string
}>()
const active = ref<number>()

// Points keep the distance of their dates, so a gap in the records stays a gap in the line.
const plotted = computed(() => {
  const times = props.points.map(({ date }) => Date.parse(date))
  const values = props.points.map(({ value }) => value)
  const first = times[0]!
  const span = times[times.length - 1]! - first
  const low = Math.min(...values)
  const high = Math.max(...values)
  return props.points.map((point, index) => ({
    ...point,
    x: (span ? (times[index]! - first) / span : index / (props.points.length - 1)) * 100,
    y: high === low ? 50 : (high - point.value) / (high - low) * 100,
  }))
})
const line = computed(() => plotted.value.map(({ x, y }, index) => `${index ? 'L' : 'M'}${x} ${y}`).join(' '))
const range = computed(() => {
  const values = props.points.map(({ value }) => value)
  return [...new Set([Math.max(...values), Math.min(...values)])].map(props.formatValue)
})
const ends = computed(() => [plotted.value[0]!, plotted.value[plotted.value.length - 1]!])
const shown = computed(() => plotted.value[active.value ?? plotted.value.length - 1]!)
const summary = computed(() => `${props.label}: ${ends.value.map(({ date, value }) => `${props.formatDate(date)} ${props.formatValue(value)}`).join(' → ')}`)

function track(event: PointerEvent) {
  const { left, width } = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const position = (event.clientX - left) / width * 100
  const distances = plotted.value.map(({ x }) => Math.abs(x - position))
  active.value = distances.indexOf(Math.min(...distances))
}
</script>

<!-- One figure over time. Pointing anywhere at it, or touching it, reads out the nearest record; two records make a line. -->
<template>
  <figure v-if="points.length >= 2" class="grid gap-1">
    <figcaption class="flex flex-wrap justify-between gap-x-2 text-caption">
      <span class="font-medium">{{ label }}</span>
      <span v-if="active !== undefined" class="text-muted-foreground tabular-nums"><b class="font-semibold text-foreground">{{ formatValue(shown.value) }}</b> · {{ formatDate(shown.date) }}</span>
    </figcaption>
    <div class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-2 text-micro text-muted-foreground tabular-nums">
      <div class="flex h-14 flex-col leading-2" :class="range.length > 1 ? 'justify-between' : 'justify-center'"><span v-for="value in range" :key="value">{{ value }}</span></div>
      <div
        class="relative my-1 mr-1 h-12 cursor-crosshair touch-pan-y before:absolute before:-inset-1" role="img" :aria-label="summary"
        @pointermove="track" @pointerdown="track" @pointerleave="active = undefined"
      >
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" class="pointer-events-none absolute inset-0 size-full overflow-visible" aria-hidden="true">
          <path d="M0 0H100M0 100H100" class="stroke-border" vector-effect="non-scaling-stroke" />
          <path :d="line" class="fill-none stroke-primary-ink stroke-2" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        </svg>
        <span v-if="active !== undefined" class="pointer-events-none absolute -inset-y-1 w-px -translate-x-1/2 bg-border-strong" :style="{ left: `${shown.x}%` }"></span>
        <span
          class="pointer-events-none absolute size-2 -translate-1/2 rounded-full border-2 border-card bg-primary-ink" :style="{ left: `${shown.x}%`, top: `${shown.y}%` }"
        ></span>
      </div>
      <p class="col-start-2 flex justify-between gap-2"><time v-for="{ date } in ends" :key="date" :datetime="date">{{ formatDate(date) }}</time></p>
    </div>
  </figure>
</template>

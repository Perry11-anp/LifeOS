<script setup lang="ts">
import { computed, ref, watchEffect } from 'vue'
import type { HealthRecord } from '../health'
import { resolvedTheme } from '../theme'

const props = defineProps<{ records: HealthRecord[]; kind: 'weight' | 'sleep' }>()
const chart = ref<HTMLCanvasElement>()
const samples = computed(() => props.records
  .filter((record) => record.kind === props.kind)
  .slice(0, 30)
  .reverse())
const label = computed(() => props.kind === 'weight' ? '体重趋势' : '睡眠趋势')

watchEffect((onCleanup) => {
  // Colours come from the page tokens, so a change of appearance redraws the chart.
  void resolvedTheme.value
  const canvas = chart.value
  const context = canvas?.getContext('2d')
  if (!canvas || !context || samples.value.length < 2) return
  const points = samples.value.map((record) => ({
    day: Date.parse(record.date),
    value: record.value / (props.kind === 'weight' ? 100 : 1),
  }))
  const first = points[0]!
  const last = points[points.length - 1]!
  const low = Math.min(...points.map(({ value }) => value))
  const high = Math.max(...points.map(({ value }) => value))
  const observer = new ResizeObserver(([entry]) => {
    if (!entry) return
    const { width, height } = entry.contentRect
    if (!width || !height) return

    const scale = window.devicePixelRatio
    canvas.width = Math.round(width * scale)
    canvas.height = Math.round(height * scale)
    context.scale(scale, scale)

    const left = 48
    const right = width - 14
    const top = 17
    const bottom = height - 20
    const coordinates = points.map(({ day, value }, index) => ({
      x: left + (right - left) * (first.day === last.day ? index / (points.length - 1) : (day - first.day) / (last.day - first.day)),
      y: low === high ? (top + bottom) / 2 : bottom - (value - low) * (bottom - top) / (high - low),
    }))
    const theme = getComputedStyle(canvas)
    const line = theme.getPropertyValue('--accent-ink').trim()
    context.fillStyle = theme.getPropertyValue('--muted').trim()
    context.font = `${theme.fontSize} ${theme.fontFamily}`
    context.fillText(String(high), 3, top + 4)
    if (high !== low) context.fillText(String(low), 3, bottom + 4)
    context.strokeStyle = theme.getPropertyValue('--line-strong').trim()
    context.beginPath()
    context.moveTo(left, top)
    context.lineTo(left, bottom)
    context.lineTo(right, bottom)
    context.stroke()
    context.beginPath()
    coordinates.forEach(({ x, y }, index) => {
      if (index) context.lineTo(x, y)
      else context.moveTo(x, y)
    })
    context.lineWidth = 2
    context.strokeStyle = line
    context.stroke()
    context.fillStyle = line
    for (const { x, y } of coordinates) {
      context.beginPath()
      context.arc(x, y, 3, 0, 2 * Math.PI)
      context.fill()
    }
  })
  observer.observe(canvas)
  onCleanup(() => observer.disconnect())
})
</script>

<template>
  <figure v-if="samples.length >= 2" class="health-trend">
    <figcaption>{{ label }}（{{ kind === 'weight' ? '公斤' : '分钟' }}）</figcaption>
    <canvas ref="chart" :aria-label="label" role="img" width="620" height="140" />
    <div class="chart-dates planning-meta">
      <time :datetime="samples[0]?.date">{{ samples[0]?.date }}</time>
      <time :datetime="samples[samples.length - 1]?.date">{{ samples[samples.length - 1]?.date }}</time>
    </div>
  </figure>
</template>

<style scoped>
.health-trend {
  margin: var(--space-4) 0 0;
  padding: var(--space-4);
  border-radius: var(--radius-card);
  background: var(--surface-subtle);
}
.health-trend figcaption { font-size: var(--text-small); font-weight: 600; }
.health-trend canvas {
  display: block;
  width: 100%;
  height: auto;
  min-height: 100px;
  aspect-ratio: 31 / 7;
  /* The axis labels are drawn at the caption size, read back in pixels. */
  font-size: var(--text-caption);
}
.chart-dates {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  padding-inline: 48px 14px;
  gap: 4px 12px;
}
</style>

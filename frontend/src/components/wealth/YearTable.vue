<script setup lang="ts">
import { computed, onMounted, useTemplateRef } from 'vue'
import { RouterLink } from 'vue-router'
import { t } from '@/i18n'
import { shortMonthName } from '@/i18n/format'
import { money, wealthKinds, wealthMonthLink } from '@/wealth'
import type { WealthItem, WealthMonth } from '@/wealth'

const props = defineProps<{ label: string; months: WealthMonth[]; items: WealthItem[]; selected: string }>()

function status({ confirmed, draft }: WealthMonth) {
  return t(confirmed ? draft ? 'wealth.state.correcting' : 'wealth.state.confirmed' : draft ? 'wealth.state.draft' : 'wealth.state.open')
}

interface Line { key: string; label: string; strong?: boolean; value: (month: WealthMonth) => string }
const groups = computed<{ key: string; label?: string; lines: Line[] }[]>(() => [
  { key: 'cash', lines: (['income', 'expenses', 'surplus'] as const).map((field) => ({ key: field, label: t(`wealth.${field}`), value: (month) => money(month[field]) })) },
  ...wealthKinds.map((kind) => ({
    key: kind, label: t(`wealth.kind.${kind}`),
    lines: props.items.filter((item) => item.kind === kind).map((item) => ({
      key: String(item.id), label: item.name, value: (month: WealthMonth) => money((month.confirmed?.balances ?? month.draft)?.[item.id]),
    })),
  })).filter(({ lines }) => lines.length),
  {
    key: 'review', lines: [
      { key: 'status', label: t('wealth.status'), value: status },
      { key: 'netWorth', label: t('wealth.confirmedNetWorth'), strong: true, value: (month) => money(month.confirmed?.netWorth) },
    ],
  },
])

// Twelve months rarely fit, so the table opens at the month being looked at.
const scroller = useTemplateRef('scroller')
onMounted(() => {
  const box = scroller.value
  const month = box?.querySelector<HTMLElement>('th[aria-current]')
  const names = box?.querySelector<HTMLElement>('th')
  if (box && month && names) box.scrollLeft = month.offsetLeft - names.offsetWidth - (box.clientWidth - names.offsetWidth - month.offsetWidth) / 2
})
const cell = 'border-b border-border px-2 py-1'
const amount = `${cell} text-right whitespace-nowrap`
const head = 'sticky left-0 z-1 bg-card text-left font-medium wrap-anywhere'
</script>

<!-- The whole year at a glance. It scrolls sideways under the names, which stay. -->
<template>
  <div ref="scroller" class="focus-ring relative overflow-x-auto overscroll-x-contain rounded-control border border-border" role="region" :aria-label="label" tabindex="0">
    <table class="w-full border-separate border-spacing-0 text-caption tabular-nums">
      <thead>
        <tr>
          <th scope="col" :class="[cell, head, 'min-w-20 max-w-24 font-normal text-muted-foreground']">{{ t('wealth.tableHead') }}</th>
          <th v-for="{ month } in months" :key="month" scope="col" :aria-current="month === selected ? 'true' : undefined" :class="[amount, { 'bg-primary-soft': month === selected }]">
            <RouterLink :to="wealthMonthLink(month)" class="hit-area focus-ring rounded-full font-medium text-primary-ink underline-offset-4 hover:underline">{{ shortMonthName(month) }}</RouterLink>
          </th>
        </tr>
      </thead>
      <tbody v-for="group in groups" :key="group.key">
        <tr v-if="group.label"><th scope="rowgroup" :colspan="months.length + 1" :class="[cell, 'bg-muted text-left']"><span class="sticky left-2 text-muted-foreground">{{ group.label }}</span></th></tr>
        <tr v-for="line in group.lines" :key="line.key" :class="{ 'font-semibold': line.strong }">
          <th scope="row" :class="[cell, head]">{{ line.label }}</th>
          <td v-for="month in months" :key="month.month" :class="[amount, { 'bg-primary-soft': month.month === selected }]">{{ line.value(month) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

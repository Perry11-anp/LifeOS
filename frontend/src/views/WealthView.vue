<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { AsyncContent } from '@/components/ui/async-content'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { PeriodNav } from '@/components/ui/period-nav'
import { TaskProgress } from '@/components/ui/progress'
import { Select } from '@/components/ui/select'
import { Stat } from '@/components/ui/stat'
import { TrendChart } from '@/components/ui/trend-chart'
import MonthCashFlow from '@/components/wealth/MonthCashFlow.vue'
import MonthReview from '@/components/wealth/MonthReview.vue'
import YearTable from '@/components/wealth/YearTable.vue'
import { useRecords } from '@/composables/records'
import { t } from '@/i18n'
import { formatMonth, formatYear, monthName, shortMonthName } from '@/i18n/format'
import { money, readWealth, wealthMonthLink } from '@/wealth'

const route = useRoute()
const router = useRouter()
const linkedMonth = computed(() => {
  const value = route.query.month
  if (typeof value === 'string' && /^(?!0000)[0-9]{4}-(0[1-9]|1[0-2])$/.test(value)) return value
})
const requestedYear = computed(() => {
  if (linkedMonth.value) return Number(linkedMonth.value.slice(0, 4))
  const value = route.query.year
  if (typeof value === 'string' && /^[0-9]{1,4}$/.test(value) && Number(value) > 0) return Number(value)
})
const records = useRecords(() => readWealth(requestedYear.value))
const { data, loadError, load } = records
watch(requestedYear, () => load())

const year = computed(() => requestedYear.value ?? (data.value ? Number(data.value.today.slice(0, 4)) : 0))
const yearOptions = computed(() => {
  const now = Number(data.value?.today.slice(0, 4))
  const years = [...Array.from({ length: 6 }, (_, index) => now + 1 - index), year.value]
  return [...new Set(years)].sort((a, b) => b - a).map((value) => ({ value, label: formatYear(value) }))
})
// The same month of another year, so a comparison takes one tap.
function showYear(value?: number) {
  const month = selected.value?.month.slice(4) ?? '-01'
  if (value) void router.push(wealthMonthLink(`${String(value).padStart(4, '0')}${month}`))
}

const selected = computed(() => {
  const month = linkedMonth.value ?? data.value?.today.slice(0, 7)
  return data.value?.months.find((record) => record.month === month) ?? data.value?.months[0]
})
const monthOptions = computed(() => (data.value?.months ?? []).map(({ month }) => ({ value: month, label: monthName(month) })))
function showMonth(step: number) {
  const [current, month] = selected.value!.month.split('-').map(Number) as [number, number]
  const next = new Date(Date.UTC(current, month - 1 + step, 1))
  void router.push(wealthMonthLink(next.toISOString().slice(0, 7)))
}

const points = computed(() => (data.value?.months ?? []).flatMap(({ month, confirmed }) => confirmed ? [{ date: month, value: confirmed.netWorth }] : []))
const confirmed = computed(() => points.value.length)
// The headline net worth is the year-end figure once December is confirmed, otherwise the latest confirmed month,
// compared with the confirmed month before it.
const netWorth = computed(() => {
  const latest = data.value?.latestConfirmed
  if (!data.value || !latest) return
  const index = points.value.findIndex(({ date }) => date === latest.month)
  const previous = index > 0 ? points.value[index - 1] : undefined
  return {
    label: t(data.value.yearEnd !== null ? 'wealth.yearEnd' : 'wealth.latestNetWorth'),
    value: data.value.yearEnd ?? latest.netWorth, month: latest.month,
    change: previous && { amount: latest.netWorth - previous.value, since: previous.date },
  }
})

function signedMoney(cents: number) {
  return `${cents > 0 ? '+' : cents < 0 ? '−' : '±'}${money(Math.abs(cents))}`
}
</script>

<template>
  <PageHeader :title="t('nav.wealth')">
    <PeriodNav
      v-if="data" :label="t('wealth.year')" :previous-label="t('date.previousYear')" :next-label="t('date.nextYear')" class="max-md:w-full max-md:justify-between"
      :previous-disabled="year <= 1" :next-disabled="year >= 9999" @previous="showYear(year - 1)" @next="showYear(year + 1)"
    ><Select :model-value="year" plain :label="t('wealth.year')" :options="yearOptions" @update:model-value="showYear" /></PeriodNav>
  </PageHeader>
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <div v-if="data && selected" class="grid gap-4 transition-opacity max-md:gap-3" :class="{ 'pointer-events-none opacity-50': data.year !== year }">
      <Panel :title="t('wealth.summary', { year: formatYear(data.year) })">
        <div class="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-[2fr_1fr_1fr_1fr]">
          <Stat large class="max-lg:col-span-full" :label="netWorth?.label ?? t('wealth.latestNetWorth')" :value="netWorth && money(netWorth.value)" :empty="t('wealth.noReview')">
            <template v-if="netWorth" #default>
              <template v-if="netWorth.change">{{ t('wealth.since', { month: monthName(netWorth.change.since) }) }} <strong
                class="font-semibold tabular-nums" :class="netWorth.change.amount > 0 ? 'text-positive' : netWorth.change.amount < 0 ? 'text-destructive' : 'text-foreground'"
              >{{ signedMoney(netWorth.change.amount) }}</strong> · </template>{{ t('wealth.confirmedIn', { month: formatMonth(netWorth.month) }) }}
            </template>
          </Stat>
          <Stat
            :label="t('wealth.monthSurplus', { month: monthName(selected.month) })" :value="selected.surplus === null ? undefined : money(selected.surplus)" :empty="t('wealth.notEntered')"
          ><template v-if="selected.income !== null || selected.expenses !== null" #default>
            <span class="block tabular-nums">{{ t('wealth.incomeOf', { amount: money(selected.income) }) }}</span><span class="block tabular-nums">{{ t('wealth.expensesOf', { amount: money(selected.expenses) }) }}</span>
          </template></Stat>
          <Stat :label="t(data.cashFlow.recorded === 12 ? 'wealth.yearSurplus' : 'wealth.surplusSoFar')" :value="money(data.cashFlow.surplus)">
            <span class="block tabular-nums">{{ t('wealth.incomeOf', { amount: money(data.cashFlow.income) }) }}</span><span class="block tabular-nums">{{ t('wealth.expensesOf', { amount: money(data.cashFlow.expenses) }) }}</span>
          </Stat>
          <Stat :label="t('wealth.yearChange')" :value="data.yearChange === null ? undefined : signedMoney(data.yearChange)" :empty="t('wealth.nothingToCompare')" />
        </div>
        <TrendChart :label="t('wealth.netWorthTrend')" :points="points" :format-value="money" :format-date="shortMonthName" />
        <div class="grid gap-3 md:grid-cols-2">
          <TaskProgress :label="t('wealth.cashFlowProgress')" :completed="data.cashFlow.recorded" :total="data.months.length" />
          <TaskProgress :label="t('wealth.reviewProgress')" :completed="confirmed" :total="data.months.length" />
        </div>
        <p v-if="data.cashFlow.missing.length" class="text-caption text-muted-foreground">
          {{ t('wealth.missing', { months: data.cashFlow.missing.map((month) => shortMonthName(`${String(data!.year).padStart(4, '0')}-${String(month).padStart(2, '0')}`)).join(t('common.separator')) }) }}
        </p>
      </Panel>

      <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h2 class="text-heading">{{ t('wealth.monthEntry') }}</h2>
        <PeriodNav
          :label="t('wealth.month')" :previous-label="t('date.previousMonth')" :next-label="t('date.nextMonth')" class="ml-auto max-md:ml-0 max-md:w-full max-md:justify-between"
          @previous="showMonth(-1)" @next="showMonth(1)"
        ><Select :model-value="selected.month" plain :label="t('wealth.month')" :options="monthOptions" @update:model-value="$event && router.push(wealthMonthLink($event))" /></PeriodNav>
      </div>
      <MonthCashFlow :key="`cash-${selected.month}`" :record="selected" :records="records" />
      <MonthReview :key="`review-${selected.month}`" :record="selected" :items="data.items" :records="records" />

      <Panel :title="t('wealth.yearTable')"><YearTable :key="data.year" :label="t('wealth.yearTable')" :months="data.months" :items="data.items" :selected="selected.month" /></Panel>
    </div>
  </AsyncContent>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import TaskProgress from '../components/TaskProgress.vue'
import WealthMonthEditor from '../components/WealthMonthEditor.vue'
import { money, monthLabel, monthNumber, readWealth, wealthMonthLink } from '../wealth'
import type { WealthItem, WealthMonth, WealthYear } from '../wealth'

const route = useRoute()
const router = useRouter()
const data = ref<WealthYear>()
const yearInput = ref<number | string>('')
const loading = ref(false)
const error = ref('')
let sequence = 0

const linkedMonth = computed(() => {
  const value = route.query.month
  if (typeof value === 'string' && /^(?!0000)[0-9]{4}-(0[1-9]|1[0-2])$/.test(value)) return value
})
const year = computed(() => {
  if (linkedMonth.value) return Number(linkedMonth.value.slice(0, 4))
  const value = route.query.year
  if (typeof value === 'string' && /^[0-9]{1,4}$/.test(value) && Number(value) > 0) return Number(value)
})
const selected = computed(() => {
  if (!data.value) return
  const month = linkedMonth.value ?? data.value.today.slice(0, 7)
  return data.value.months.find((record) => record.month === month) ?? data.value.months[0]
})
const groups = computed(() => [
  { name: '资产', items: data.value?.items.filter((item) => item.kind === 'asset') ?? [] },
  { name: '负债', items: data.value?.items.filter((item) => item.kind === 'liability') ?? [] },
].filter((group) => group.items.length))
const confirmedMonths = computed(() => data.value?.months.filter((month) => month.confirmed).length ?? 0)

const reviewColumns = computed(() => {
  const months = data.value?.months ?? []
  return [
    { label: '未盘点', months: months.filter((month) => !month.confirmed && !month.draft) },
    { label: '有盘点草稿', months: months.filter((month) => month.draft) },
    { label: '已确认', months: months.filter((month) => month.confirmed && !month.draft) },
  ]
})

function displayedBalance(month: WealthMonth, item: WealthItem) {
  return (month.confirmed?.balances ?? month.draft)?.[item.id]
}

function reviewStatus(month: WealthMonth) {
  if (month.confirmed) return month.draft ? '已确认 · 有更正草稿' : '已确认'
  return month.draft ? '草稿' : '未盘点'
}

async function load() {
  const request = ++sequence
  loading.value = true
  error.value = ''
  try {
    const latest = await readWealth(year.value)
    if (request === sequence) {
      data.value = latest
      yearInput.value = latest.year
    }
  } catch (cause) {
    if (request === sequence) error.value = (cause as Error).message
  } finally {
    if (request === sequence) loading.value = false
  }
}

function changeYear() {
  if (Number(yearInput.value) === data.value?.year) return
  void router.push({ name: 'wealth', query: { year: Number(yearInput.value) } })
}

watch(year, () => {
  data.value = undefined
  void load()
}, { immediate: true })
</script>

<template>
  <header class="page-header planning-header">
    <h1>财富管理</h1>
    <form class="planning-year" @submit.prevent="changeYear">
      <label for="wealth-year">查看年份</label>
      <input id="wealth-year" v-model="yearInput" type="number" min="1" max="9999" step="1" required :disabled="loading" />
      <button class="secondary-button" type="submit" :disabled="loading">切换年份</button>
    </form>
  </header>
  <p v-if="loading && !data" class="loading" role="status">正在读取财富记录…</p>
  <div v-if="error" class="load-error">
    <p class="error-message" role="alert">{{ error }}</p>
    <button class="secondary-button" type="button" @click="load">重新加载</button>
  </div>
  <div v-if="data && selected" class="planning-view">
    <section class="panel planning-panel" aria-labelledby="wealth-year-summary">
      <div class="planning-header">
        <h2 id="wealth-year-summary">{{ data.year }} 年汇总</h2>
      </div>
      <div class="record-board">
        <TaskProgress label="年度收支录入进度" :completed="data.cashFlow.recorded" :total="data.months.length" unit="个月" />
        <TaskProgress label="年度盘点确认进度" :completed="confirmedMonths" :total="data.months.length" unit="个月" />
      </div>
      <h3 class="wealth-subheading">{{ data.cashFlow.recorded === 12 ? '年度收支' : '截至目前合计' }}</h3>
      <dl class="wealth-totals">
        <div><dt>总收入</dt><dd>{{ money(data.cashFlow.income) }}</dd></div>
        <div><dt>总支出</dt><dd>{{ money(data.cashFlow.expenses) }}</dd></div>
        <div><dt>结余</dt><dd>{{ money(data.cashFlow.surplus) }}</dd></div>
      </dl>
      <p v-if="data.cashFlow.missing.length" class="planning-meta">
        待补录月份 {{ data.cashFlow.missing.join('、') }} 月
      </p>
      <div class="planning-subsection">
        <h3>净资产</h3>
        <dl class="wealth-totals">
          <div v-if="data.yearEnd !== null"><dt>年末净资产</dt><dd>{{ money(data.yearEnd) }}</dd></div>
          <div v-else>
            <dt>最近确认的净资产</dt>
            <dd v-if="data.latestConfirmed">
              {{ money(data.latestConfirmed.netWorth) }}
              <span class="planning-meta">{{ monthLabel(data.latestConfirmed.month) }}</span>
            </dd>
            <dd v-else class="planning-meta">暂无已确认盘点</dd>
          </div>
          <div>
            <dt>年末同比增减</dt>
            <dd v-if="data.yearChange !== null">{{ data.yearChange > 0 ? '+' : '' }}{{ money(data.yearChange) }}</dd>
            <dd v-else class="planning-meta">暂无对比</dd>
          </div>
        </dl>
      </div>
    </section>

    <div class="planning-year month-control">
      <label for="wealth-month">录入月份</label>
      <select
        id="wealth-month" :value="selected.month"
        @change="router.push(wealthMonthLink(($event.target as HTMLSelectElement).value))"
      >
        <option v-for="record in data.months" :key="record.month" :value="record.month">{{ monthNumber(record.month) }} 月</option>
      </select>
    </div>

    <WealthMonthEditor :key="selected.month" :record="selected" :items="data.items" :refresh="load" />

    <section class="panel planning-panel" aria-label="月度盘点看板">
      <h2>月度盘点看板</h2>
      <div class="record-board">
        <section v-for="column in reviewColumns" :key="column.label" class="record-board-column" :aria-label="column.label">
          <h3>{{ column.label }}</h3>
          <p v-if="!column.months.length" class="planning-meta">暂无月份</p>
          <ul v-else class="planning-menu">
            <li v-for="record in column.months" :key="record.month">
              <RouterLink :to="wealthMonthLink(record.month)" :aria-current="record.month === selected.month ? 'true' : undefined">
                {{ monthNumber(record.month) }} 月盘点
                <span class="planning-meta">{{ reviewStatus(record) }}</span>
                <span v-if="record.confirmed" class="planning-meta">净资产 {{ money(record.confirmed.netWorth) }}</span>
              </RouterLink>
            </li>
          </ul>
        </section>
      </div>
    </section>

    <section class="panel planning-panel" aria-labelledby="wealth-year-table">
      <h2 id="wealth-year-table">全年盘点表</h2>
      <div class="wealth-table-scroll" role="region" aria-labelledby="wealth-year-table" tabindex="0">
        <table aria-label="全年收支与资产负债">
          <thead>
            <tr>
              <th scope="col">项目（元）</th>
              <th v-for="record in data.months" :key="record.month" scope="col">
                <RouterLink
                  :to="wealthMonthLink(record.month)" :aria-current="record.month === selected.month ? 'true' : undefined"
                >{{ monthNumber(record.month) }} 月</RouterLink>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="field in (['income', 'expenses', 'surplus'] as const)" :key="field">
              <th scope="row">{{ { income: '收入', expenses: '支出', surplus: '结余' }[field] }}</th>
              <td v-for="record in data.months" :key="record.month">{{ money(record[field]) }}</td>
            </tr>
          </tbody>
          <tbody v-for="group in groups" :key="group.name">
            <tr class="wealth-group"><th scope="rowgroup" colspan="13">{{ group.name }}</th></tr>
            <tr v-for="item in group.items" :key="item.id">
              <th scope="row">{{ item.name }}</th>
              <td v-for="record in data.months" :key="record.month">{{ money(displayedBalance(record, item)) }}</td>
            </tr>
          </tbody>
          <tbody>
            <tr>
              <th scope="row">盘点状态</th>
              <td v-for="record in data.months" :key="record.month">{{ reviewStatus(record) }}</td>
            </tr>
            <tr class="wealth-group">
              <th scope="row">已确认净资产</th>
              <td v-for="record in data.months" :key="record.month">{{ money(record.confirmed?.netWorth) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.wealth-subheading { margin-top: var(--space-4); }
.wealth-totals {
  display: flex;
  gap: var(--space-3) var(--space-6);
  flex-wrap: wrap;
  margin: var(--space-3) 0;
}

.wealth-totals dt { color: var(--muted); font-size: var(--text-caption); }
.wealth-totals dd { margin: 4px 0 0; font-weight: 600; font-variant-numeric: tabular-nums; }
.wealth-totals dd.planning-meta { font-weight: 400; }
.month-control select {
  min-height: 38px;
  padding: 8px 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-control);
  background: var(--field-surface);
  color: inherit;
  font: inherit;
}

.wealth-table-scroll {
  margin-top: 16px;
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: var(--surface);
}

table { width: 100%; border-spacing: 0; font-variant-numeric: tabular-nums; font-size: var(--text-small); }
th, td { min-width: 94px; padding: 8px 12px; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }
th:first-child { position: sticky; left: 0; min-width: 130px; max-width: 160px; background: var(--surface); text-align: left; white-space: normal; overflow-wrap: anywhere; }
thead th, thead th:first-child, .wealth-group > *, .wealth-group > th:first-child { background: var(--surface-subtle); }
thead a {
  display: inline-block;
  padding: 4px 8px;
  color: var(--green);
  text-underline-offset: 3px;
}
thead a[aria-current="true"] {
  border-radius: var(--radius-control);
  background: var(--active);
  box-shadow: inset 0 0 0 1px var(--active-line);
  text-decoration-thickness: 2px;
}
tbody:last-child tr:last-child > * { border-bottom: 0; }

@media (width < 768px) {
  .month-control select,
  thead a {
    min-height: var(--touch-target);
  }

  .month-control select {
    font-size: var(--subheading-size);
  }

  thead a {
    min-width: var(--touch-target);
    align-content: center;
    text-align: center;
  }
}
</style>

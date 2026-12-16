<script setup lang="ts">
import { computed, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddButton from '../components/AddButton.vue'
import DeleteRecordButton from '../components/DeleteRecordButton.vue'
import HealthActivityRow from '../components/HealthActivityRow.vue'
import HealthTrend from '../components/HealthTrend.vue'
import RowMoreButton from '../components/RowMoreButton.vue'
import TaskProgress from '../components/TaskProgress.vue'
import { deleteOccurrence, healthKinds, healthValue, intervals, readHealth, saveHealthRecord, saveOccurrence, saveSchedule } from '../health'
import type { HealthRecord } from '../health'
import { useQuickCreate } from '../quick-create'

const route = useRoute()
const router = useRouter()
const data = ref<Awaited<ReturnType<typeof readHealth>>>()
const busy = ref(false)
const loadError = ref('')
const error = ref('')
const filter = ref<'all' | HealthRecord['kind']>('all')
const recordForm = ref<{ original?: HealthRecord; kind: HealthRecord['kind']; date: string; name: string; value: number | string }>()
const recordComposer = useTemplateRef<HTMLFormElement>('record-composer')
const scheduleForm = ref<{ name: string; startsOn: string; intervalDays: number; endsOn: string }>()
const endForm = ref<{ id: number; endsOn: string; startsOn: string }>()
const openRow = ref<string>()

function toggleRow(key: string) {
  openRow.value = openRow.value === key ? undefined : key
}

function recordKey(record: HealthRecord) {
  return record.id === null ? `result-${record.scheduleId}-${record.originalDate}` : `record-${record.id}`
}
let sequence = 0

const selectedDate = computed(() => {
  const value = route.query.date
  return typeof value === 'string' && /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value) ? value : undefined
})
const history = computed(() => data.value?.records.filter((record) => filter.value === 'all' || filter.value === record.kind))
function daysBefore(date: string, days: number) {
  const day = new Date(`${date}T00:00:00Z`)
  day.setUTCDate(day.getUTCDate() - days)
  return day.toISOString().slice(0, 10)
}

function signedWeight(delta: number) {
  const value = Math.abs(delta) / 100
  return `${delta > 0 ? '+' : delta < 0 ? '−' : '±'}${value} 公斤`
}

function duration(minutes: number) {
  const hours = Math.floor(minutes / 60)
  const rest = Math.round(minutes % 60)
  return hours ? `${hours} 小时${rest ? ` ${rest} 分` : ''}` : `${rest} 分钟`
}

// The overview leads with the latest weight and compares it with the last weighing at least a week earlier,
// falling back to the earliest one; sleep and exercise summarise the seven days up to today.
const overview = computed(() => {
  if (!data.value) return
  const { records, today } = data.value
  const weights = records.filter((record) => record.kind === 'weight')
  const latest = weights[0]
  const weekBefore = latest && daysBefore(latest.date, 7)
  const reference = latest && (weights.find((record) => record.date <= weekBefore!) ?? weights[weights.length - 1])
  const since = daysBefore(today, 6)
  const recent = records.filter((record) => record.date >= since && record.date <= today)
  const sleep = recent.filter((record) => record.kind === 'sleep')
  const exercise = recent.filter((record) => record.kind === 'exercise')
  if (!latest && !sleep.length && !exercise.length) return
  return {
    weight: latest && {
      value: latest.value / 100,
      date: latest.date,
      change: reference && reference !== latest
        ? { text: signedWeight(latest.value - reference.value), since: reference.date }
        : undefined,
    },
    sleep: sleep.length ? duration(sleep.reduce((sum, record) => sum + record.value, 0) / sleep.length) : undefined,
    sleepNights: sleep.length,
    exercise: exercise.length ? exercise.reduce((sum, record) => sum + record.value, 0) : undefined,
    exerciseCount: exercise.length,
  }
})
const completedActivities = computed(() => (data.value?.activities ?? []).filter((activity) => activity.performedOn))

const activityColumns = computed(() => {
  const activities = data.value?.activities ?? []
  return [
    { label: '待完成运动', items: activities.filter((activity) => !activity.performedOn) },
    { label: '已完成运动', items: completedActivities.value },
  ]
})

async function load() {
  const request = ++sequence
  loadError.value = ''
  try {
    const latest = await readHealth(selectedDate.value)
    if (request === sequence) data.value = latest
  } catch (cause) {
    if (request === sequence) loadError.value = (cause as Error).message
  }
}

async function submit(operation: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await operation()
    await load()
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

function openRecord(record?: HealthRecord) {
  recordForm.value = {
    original: record, kind: record?.kind ?? 'weight', date: record?.date ?? data.value?.today ?? '',
    name: record?.name ?? '', value: record ? record.value / (record.kind === 'weight' ? 100 : 1) : '',
  }
  error.value = ''
}

function submitRecord() {
  const form = recordForm.value
  if (!form) return
  void submit(async () => {
    const original = form.original
    const value = Math.round(Number(form.value) * (form.kind === 'weight' ? 100 : 1))
    if (original?.scheduleId && original.originalDate) {
      await saveOccurrence({ scheduleId: original.scheduleId, originalDate: original.originalDate }, {
        performedOn: form.date, minutes: value,
      })
    } else {
      await saveHealthRecord({
        date: form.date, kind: original ? undefined : form.kind, value,
        name: form.kind === 'exercise' ? form.name : undefined,
      }, original?.id ?? undefined)
    }
    recordForm.value = undefined
  })
}

function openSchedule() {
  scheduleForm.value = { name: '', startsOn: data.value?.date ?? '', intervalDays: 0, endsOn: '' }
  error.value = ''
}

function submitSchedule() {
  const form = scheduleForm.value
  if (!form) return
  void submit(async () => {
    await saveSchedule({ ...form, endsOn: form.intervalDays ? form.endsOn || null : null })
    scheduleForm.value = undefined
  })
}

function submitEndDate() {
  const form = endForm.value
  if (!form) return
  void submit(async () => {
    await saveSchedule({ endsOn: form.endsOn || null }, form.id)
    endForm.value = undefined
  })
}

function changeDate(event: Event) {
  const date = (event.target as HTMLInputElement).value
  void router.push({ name: 'health', query: date ? { date } : {} })
}

function scheduleDeleted(id: number) {
  if (endForm.value?.id === id) endForm.value = undefined
  if (recordForm.value?.original?.scheduleId === id) recordForm.value = undefined
  void load()
}

function removeResult(record: HealthRecord) {
  if (!record.scheduleId || !record.originalDate) return Promise.reject(new Error('找不到该次运动。'))
  return deleteOccurrence({ scheduleId: record.scheduleId, originalDate: record.originalDate }, 'delete-result')
}

function recordDeleted(record: HealthRecord) {
  const original = recordForm.value?.original
  if (original?.id === record.id && original.scheduleId === record.scheduleId && original.originalDate === record.originalDate) {
    recordForm.value = undefined
  }
  void load()
}

watch(selectedDate, load, { immediate: true })
watch([data, () => route.query.record], ([loaded, query]) => {
  if (loaded && query === 'new' && !recordForm.value) {
    openRecord()
    void router.replace({ name: 'health', query: { date: selectedDate.value } })
  }
})
useQuickCreate('health', () => Boolean(data.value && !loadError.value && !busy.value), () => openRecord(), recordComposer)
</script>

<template>
  <header class="page-header"><h1>健康管理</h1></header>
  <div v-if="loadError" class="load-error">
    <p class="error-message" role="alert">{{ loadError }}</p>
    <button class="secondary-button" type="button" @click="load">重新加载</button>
  </div>
  <p v-else-if="!data" class="loading" role="status">正在读取健康记录…</p>
  <div v-if="data" class="planning-view">
    <section v-if="overview" class="panel planning-panel stat-panel" aria-label="健康概览">
      <div class="stat-row" style="--stat-count: 2">
        <div v-if="overview.weight" class="stat stat-primary">
          <p class="stat-label">当前体重</p>
          <p class="stat-hero">{{ overview.weight.value }}<span>公斤</span></p>
          <p class="stat-meta">
            <span v-if="overview.weight.change">
              较 <time :datetime="overview.weight.change.since">{{ overview.weight.change.since }}</time>&nbsp;<strong
                class="stat-delta">{{ overview.weight.change.text }}</strong> ·
            </span>
            <span>记录于 <time :datetime="overview.weight.date">{{ overview.weight.date }}</time></span>
          </p>
        </div>
        <div class="stat">
          <p class="stat-label">近 7 天平均睡眠</p>
          <p v-if="overview.sleep" class="stat-value">{{ overview.sleep }}</p>
          <p v-else class="stat-value stat-empty">暂无记录</p>
          <p v-if="overview.sleep" class="stat-meta">{{ overview.sleepNights }} 晚记录</p>
        </div>
        <div class="stat">
          <p class="stat-label">近 7 天运动</p>
          <p v-if="overview.exercise" class="stat-value">{{ overview.exercise }}<span>分钟</span></p>
          <p v-else class="stat-value stat-empty">暂无记录</p>
          <p v-if="overview.exercise" class="stat-meta">{{ overview.exerciseCount }} 次</p>
        </div>
      </div>
      <HealthTrend :records="data.records" kind="weight" />
    </section>
    <section class="panel planning-panel" aria-labelledby="activities">
      <div class="planning-header">
        <h2 id="activities">活动安排</h2>
        <AddButton label="安排运动" @click="openSchedule" />
      </div>
      <form v-if="scheduleForm" class="planning-form planning-subsection" aria-label="运动安排" @submit.prevent="submitSchedule">
        <label>安排的运动项目<input v-model="scheduleForm.name" maxlength="200" required /></label>
        <label>开始日期<input v-model="scheduleForm.startsOn" type="date" required /></label>
        <label>重复频率
          <select v-model.number="scheduleForm.intervalDays">
            <option :value="0">单次</option><option :value="1">每天</option><option :value="7">每周</option>
          </select>
        </label>
        <label v-if="scheduleForm.intervalDays">
          重复结束日期<input v-model="scheduleForm.endsOn" type="date" :min="scheduleForm.startsOn" />
        </label>
        <div class="planning-actions planning-wide">
          <button class="primary-button" type="submit" :disabled="busy">保存运动安排</button>
          <button class="secondary-button" type="button" @click="scheduleForm = undefined">取消</button>
        </div>
      </form>
      <div class="planning-controls planning-year">
        <label for="health-date">查看安排日期</label>
        <input id="health-date" type="date" :value="data.date" @change="changeDate" />
      </div>
      <TaskProgress
        label="当日运动完成进度" :completed="completedActivities.length" :total="data.activities.length"
        unit="次" empty="所选日期没有运动安排。"
      />
      <div v-if="data.activities.length" class="record-board health-board" aria-label="当日运动看板" role="group">
        <section v-for="column in activityColumns" :key="column.label" class="record-board-column" :aria-label="column.label">
          <h3>{{ column.label }}</h3>
          <p v-if="!column.items.length" class="planning-meta">暂无运动</p>
          <ul v-else class="planning-action-list" :aria-label="column.label">
            <HealthActivityRow
              v-for="activity in column.items" :key="`${activity.scheduleId}-${activity.originalDate}`"
              :activity="activity" :selected="String(activity.scheduleId) === route.query.activity && activity.originalDate === route.query.occurrence"
              @updated="load"
            />
          </ul>
        </section>
      </div>
      <details v-if="data.schedules.length" class="planning-subsection">
        <summary>全部运动安排</summary>
        <ul class="planning-action-list">
          <li v-for="schedule in data.schedules" :key="schedule.id" class="hover-row">
            <div class="planning-header">
              <div>
                <strong>{{ schedule.name }}</strong>
                <p class="planning-meta">
                  {{ schedule.startsOn }} · {{ intervals[schedule.intervalDays] }}
                  <span v-if="schedule.endsOn"> · 至 {{ schedule.endsOn }}</span>
                </p>
              </div>
              <div class="planning-actions health-row-actions">
                <div
                  :id="`health-schedule-actions-${schedule.id}`" class="planning-actions row-optional"
                  :class="{ expanded: openRow === `schedule-${schedule.id}` }" role="group" aria-label="运动安排操作"
                >
                <button
                  v-if="schedule.intervalDays" class="secondary-button" type="button"
                  @click="endForm = { id: schedule.id, startsOn: schedule.startsOn, endsOn: schedule.endsOn ?? '' }"
                >设置结束日期</button>
                <DeleteRecordButton
                  resource="health-schedules" :id="schedule.id" label="删除运动安排" :name="schedule.name"
                  details="这项安排会从每日计划中移除。已经完成的运动结果会作为独立健康记录保留。"
                  :disabled="busy" @deleted="scheduleDeleted(schedule.id)"
                />
                </div>
                <RowMoreButton
                  :expanded="openRow === `schedule-${schedule.id}`" label="运动安排操作"
                  :controls="`health-schedule-actions-${schedule.id}`" @toggle="toggleRow(`schedule-${schedule.id}`)"
                />
              </div>
            </div>
            <form v-if="endForm?.id === schedule.id" class="planning-form" @submit.prevent="submitEndDate">
              <label>结束日期<input v-model="endForm.endsOn" type="date" :min="endForm.startsOn" /></label>
              <div class="planning-actions planning-wide">
                <button class="primary-button" type="submit" :disabled="busy">保存结束日期</button>
                <button class="secondary-button" type="button" @click="endForm = undefined">取消</button>
              </div>
            </form>
          </li>
        </ul>
      </details>
    </section>

    <section class="panel planning-panel" aria-labelledby="records">
      <div class="planning-header">
        <h2 id="records">健康记录</h2>
        <AddButton label="记录健康数据" @click="openRecord()" />
      </div>
      <form
        v-if="recordForm" ref="record-composer" class="planning-form planning-subsection" aria-label="健康数据"
        tabindex="-1" @submit.prevent="submitRecord"
      >
        <label>记录类型
          <select v-model="recordForm.kind" :disabled="Boolean(recordForm.original)" @change="recordForm.value = ''">
            <option v-for="(kind, key) in healthKinds" :key="key" :value="key">{{ kind }}</option>
          </select>
        </label>
        <label>记录日期<input v-model="recordForm.date" type="date" required /></label>
        <label v-if="recordForm.kind === 'exercise'">运动项目
          <input v-model="recordForm.name" maxlength="200" :readonly="Boolean(recordForm.original?.scheduleId)" required />
        </label>
        <label>
          {{ { weight: '体重（公斤）', sleep: '睡眠时长（分钟）', exercise: '运动时长（分钟）' }[recordForm.kind] }}
          <input
            v-model.number="recordForm.value" type="number" :min="recordForm.kind === 'weight' ? 0.01 : 1"
            :max="recordForm.kind === 'weight' ? 1000 : 1440" :step="recordForm.kind === 'weight' ? 0.01 : 1" required
          />
        </label>
        <div class="planning-actions planning-wide">
          <button class="primary-button" type="submit" :disabled="busy">保存健康记录</button>
          <button class="secondary-button" type="button" @click="recordForm = undefined">取消</button>
        </div>
      </form>
      <HealthTrend :records="data.records" kind="sleep" />
      <label class="planning-controls health-filter">筛选记录
        <select v-model="filter"><option value="all">全部</option>
          <option v-for="(kind, key) in healthKinds" :key="key" :value="key">{{ kind }}</option>
        </select>
      </label>
      <ul v-if="history?.length" class="planning-action-list" aria-label="健康记录历史">
        <li
          v-for="record in history" :key="record.id ?? `${record.scheduleId}-${record.originalDate}`"
          class="planning-header hover-row"
        >
          <div>
            <strong>{{ record.name || healthKinds[record.kind] }}</strong>
            <p class="planning-meta"><time :datetime="record.date">{{ record.date }}</time> · {{ healthValue(record) }}</p>
          </div>
          <div class="planning-actions health-row-actions">
            <div
              :id="`health-${recordKey(record)}-actions`" class="planning-actions row-optional"
              :class="{ expanded: openRow === recordKey(record) }" role="group" aria-label="健康记录操作"
            >
            <button class="secondary-button" type="button" @click="openRecord(record)">更正记录</button>
            <DeleteRecordButton
              v-if="record.id !== null" resource="health-records" :id="record.id" label="删除健康记录"
              :name="`${record.date} ${record.name || healthKinds[record.kind]}`" :disabled="busy"
              @deleted="recordDeleted(record)"
            />
            <DeleteRecordButton
              v-else label="删除运动结果" details="本次运动会恢复为待完成。" :disabled="busy"
              :remove="() => removeResult(record)" @deleted="recordDeleted(record)"
            />
            </div>
            <RowMoreButton
              :expanded="openRow === recordKey(record)" label="健康记录操作"
              :controls="`health-${recordKey(record)}-actions`" @toggle="toggleRow(recordKey(record))"
            />
          </div>
        </li>
      </ul>
      <p v-else class="planning-empty">暂无符合筛选条件的记录。</p>
    </section>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.health-board { grid-template-columns: repeat(auto-fit, minmax(min(100%, 290px), 1fr)); }
.planning-year input { width: 10rem; }
.health-filter select {
  min-height: 40px;
  padding: 8px 36px 8px 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-control);
  background-color: var(--field-surface);
  color: inherit;
  font: inherit;
}

.health-row-actions {
  flex-wrap: nowrap;
  gap: var(--space-1);
  margin-inline-start: auto;
}

@media (hover: none) {
  .planning-header:has(> .health-row-actions) {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    row-gap: var(--space-1);
  }

  .health-row-actions {
    display: contents;
  }

  .health-row-actions > .row-optional.expanded {
    grid-row: 2;
    grid-column: 1 / -1;
    justify-content: flex-end;
  }
}

@media (width < 768px) {
  .health-filter select {
    min-height: var(--touch-target);
    font-size: var(--subheading-size);
  }
}
</style>

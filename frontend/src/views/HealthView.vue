<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddMenu from '@/components/AddMenu.vue'
import DatePopover from '@/components/DatePopover.vue'
import HealthActivityRow from '@/components/HealthActivityRow.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button } from '@/components/ui/button'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { Disclosure } from '@/components/ui/disclosure'
import type { MenuItem } from '@/components/ui/dropdown-menu'
import { DurationInput } from '@/components/ui/duration-input'
import { EmptyState } from '@/components/ui/empty-state'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { PeriodNav } from '@/components/ui/period-nav'
import { TaskProgress } from '@/components/ui/progress'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { Stat } from '@/components/ui/stat'
import { TrendChart } from '@/components/ui/trend-chart'
import { confirmDelete } from '@/composables/delete'
import { drop, put, useForm, useRecords } from '@/composables/records'
import {
  deleteOccurrence, healthKinds, healthValue, intervals, occursOn, putActivity, putResult, readHealth, saveHealthRecord, saveOccurrence, saveSchedule,
} from '@/health'
import type { HealthActivity, HealthRecord, HealthSchedule } from '@/health'
import { t } from '@/i18n'
import { addDays, formatDate, formatFullDate, formatMinutes, formatNumber } from '@/i18n/format'
import { newId, recordKey } from '@/new-records'
import { useQuickCreate } from '@/quick-create'
import { recordShortcuts, scheduleShortcuts } from '@/shortcuts'

const route = useRoute()
const router = useRouter()
const selectedDate = computed(() => {
  const value = route.query.date
  return typeof value === 'string' && /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value) ? value : undefined
})
const { data, loadError, load, apply, change } = useRecords(() => readHealth(selectedDate.value))
watch(selectedDate, () => load())
const shownDate = computed(() => selectedDate.value ?? data.value?.today ?? '')

function showDate(date?: string | null) {
  void router.push({ name: 'health', query: date && date !== data.value?.today ? { date } : {} })
}

// ---------- Overview ----------
// It leads with the latest weight and compares it with the last weighing at least a week earlier, falling back to the
// earliest one. Sleep and exercise summarise the seven days up to today.
const overview = computed(() => {
  if (!data.value) return
  const { records, today } = data.value
  const weights = records.filter(({ kind }) => kind === 'weight')
  const latest = weights[0]
  const reference = latest && (weights.find(({ date }) => date <= addDays(latest.date, -7)) ?? weights[weights.length - 1])
  const recent = records.filter(({ date }) => date > addDays(today, -7) && date <= today)
  const summary = (kind: HealthRecord['kind']) => {
    const items = recent.filter((record) => record.kind === kind)
    return { count: items.length, total: items.reduce((sum, { value }) => sum + value, 0) }
  }
  const sleep = summary('sleep')
  const exercise = summary('exercise')
  if (!latest && !sleep.count && !exercise.count) return
  const change = latest && reference && latest !== reference ? { value: latest.value - reference.value, since: reference.date } : undefined
  return { latest, change, sleep, exercise }
})

function signedWeight(delta: number) {
  return `${delta > 0 ? '+' : delta < 0 ? '−' : '±'}${formatNumber(Math.abs(delta) / 100)} ${t('unit.kilograms')}`
}

function trend(kind: HealthRecord['kind']) {
  return (data.value?.records ?? []).filter((record) => record.kind === kind).slice(0, 30).reverse()
}
const valueText = (kind: HealthRecord['kind']) => (value: number) => {
  const { value: figure, label } = healthValue({ kind, value })
  return label ? `${figure} ${label}` : figure
}

// ---------- Activities ----------
const activities = computed(() => {
  const all = data.value?.activities ?? []
  return [...all.filter(({ performedOn }) => !performedOn), ...all.filter(({ performedOn }) => performedOn)]
})
const completed = computed(() => activities.value.filter(({ performedOn }) => performedOn).length)
const intervalOptions = computed(() => intervals.map((value) => ({ value, label: t(`health.interval.${value}`) })))
const scheduleForm = useForm<{ name: string; startsOn: string; intervalDays: number; endsOn: string }>()
const ending = ref<HTMLElement>()
const endingSchedule = ref<HealthSchedule>()

function changeActivity(work: () => Promise<unknown>, after: HealthActivity) {
  return apply(work, ({ date, activities, records }) => {
    putActivity(activities, after, date)
    putResult(records, after)
  })
}

function openSchedule() {
  scheduleForm.open({ name: '', startsOn: shownDate.value, intervalDays: 0, endsOn: '' })
}

function submitSchedule() {
  const { name: entered, startsOn, intervalDays, endsOn } = scheduleForm.draft!
  const id = newId()
  const name = entered.trim()
  const values = { name, startsOn, intervalDays: intervalDays as HealthSchedule['intervalDays'], endsOn: intervalDays ? endsOn || null : null }
  void scheduleForm.send(() => apply(() => saveSchedule(values, id), ({ date, schedules, activities }) => {
    put(schedules, { id, ...values })
    if (occursOn(values, date)) activities.push({ scheduleId: id, name, originalDate: date, date, performedOn: null, minutes: null })
  }))
}

function setEnd(date: string) {
  const { id } = endingSchedule.value!
  const endsOn = date || null
  void change(() => saveSchedule({ endsOn }, id), ({ schedules }) => put(schedules, { id, endsOn }))
}

function scheduleActions(schedule: HealthSchedule): MenuItem[] {
  return [
    ...(schedule.intervalDays ? [{
      label: t('health.setEnd'), icon: 'reschedule' as const,
      run: (button: HTMLElement) => { endingSchedule.value = schedule; ending.value = button },
    }] : []),
    {
      label: t('common.delete'), icon: 'trash', destructive: true,
      run: async (anchor) => {
        if (await confirmDelete({
          name: schedule.name, description: t('health.deleteScheduleNote'), anchor, record: { resource: 'health-schedules', id: schedule.id },
        })) await load((all) => {
          drop(all.schedules, schedule.id)
          all.activities = all.activities.filter(({ scheduleId }) => scheduleId !== schedule.id)
        })
      },
    },
  ]
}

// ---------- Records ----------
const pageSize = 20
const filter = ref<'all' | HealthRecord['kind']>('all')
const filterOptions = computed(() => (['all', ...healthKinds] as const).map((value) => ({ value, label: value === 'all' ? t('health.all') : t(`health.kind.${value}`) })))
const kindOptions = computed(() => healthKinds.map((value) => ({ value, label: t(`health.kind.${value}`) })))
const history = computed(() => data.value?.records.filter(({ kind }) => filter.value === 'all' || filter.value === kind) ?? [])
const limit = ref(pageSize)
watch(filter, () => { limit.value = pageSize })
const recordName = (record: HealthRecord) => record.name || t(`health.kind.${record.kind}`)

const recordForm = useForm<{ original?: HealthRecord; kind: HealthRecord['kind']; date: string; name: string; value: number | '' }>()

function openRecord(record?: HealthRecord) {
  recordForm.open({
    // Looking at one kind, a new record is most likely of that kind too.
    original: record, kind: record?.kind ?? (filter.value === 'all' ? 'weight' : filter.value), date: record?.date ?? data.value?.today ?? '',
    name: record?.name ?? '', value: record ? record.value / (record.kind === 'weight' ? 100 : 1) : '',
  })
}

function setKind(kind: HealthRecord['kind']) {
  Object.assign(recordForm.draft!, { kind, value: '' })
}

/** What came of a planned exercise is a record too, kept with its schedule. */
function activityOf({ scheduleId, originalDate, scheduledDate, name }: HealthRecord, result: Pick<HealthActivity, 'performedOn' | 'minutes'>): HealthActivity | undefined {
  return scheduleId && originalDate && scheduledDate ? { scheduleId, originalDate, name, date: scheduledDate, ...result } : undefined
}

function submitRecord() {
  const { original, kind, date, name: entered, value: figure } = recordForm.draft!
  const value = Math.round(Number(figure) * (kind === 'weight' ? 100 : 1))
  const result = { performedOn: date, minutes: value }
  const activity = original && activityOf(original, result)
  if (activity) return void recordForm.send(() => changeActivity(() => saveOccurrence(activity, result), activity))
  const id = original?.id ?? newId()
  const name = kind === 'exercise' ? entered.trim() : undefined
  void recordForm.send(() => apply(
    () => saveHealthRecord({ date, value, kind: original ? undefined : kind, name }, id),
    ({ records }) => put(records, { id, date, value, kind, name: name ?? '' }, (record) => record.date),
  ))
}

async function removeRecord(record: HealthRecord, anchor: HTMLElement) {
  const { id } = record
  const name = t('health.recordOf', { name: recordName(record), date: formatDate(record.date) })
  if (id !== null) {
    if (await confirmDelete({ name, anchor, record: { resource: 'health-records', id } })) await load(({ records }) => drop(records, id))
    return
  }
  const activity = activityOf(record, { performedOn: null, minutes: null })!
  if (await confirmDelete({ name, description: t('health.deleteResultNote'), anchor, remove: () => deleteOccurrence(activity, 'delete-result') })) {
    await changeActivity(async () => undefined, activity)
  }
}

watch([() => Boolean(data.value), () => route.query.record], ([loaded, query]) => {
  if (!loaded || query !== 'new' || recordForm.draft) return
  openRecord()
  void router.replace({ name: 'health', query: { date: selectedDate.value } })
}, { immediate: true })
useQuickCreate('health', () => Boolean(data.value && !loadError.value), () => openRecord())
</script>

<template>
  <PageHeader :title="t('nav.health')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <template v-if="data">
      <Panel v-if="overview" :aria-label="t('health.overview')">
        <div class="grid grid-cols-2 gap-x-3 gap-y-3 md:grid-cols-[2fr_1fr_1fr]">
          <Stat
            large class="max-md:col-span-2" :label="t('health.currentWeight')" :value="overview.latest && formatNumber(overview.latest.value / 100)" :unit="t('unit.kilograms')" :empty="t('health.noRecord')"
          >
            <template v-if="overview.latest" #default>
              <template v-if="overview.change">{{ t('health.since', { date: formatDate(overview.change.since) }) }} <strong class="font-semibold text-foreground tabular-nums">{{ signedWeight(overview.change.value) }}</strong> · </template>{{ t('health.recordedOn', { date: formatDate(overview.latest.date) }) }}
            </template>
          </Stat>
          <Stat
            :label="t('health.averageSleep')" :value="overview.sleep.count ? formatMinutes(overview.sleep.total / overview.sleep.count) : undefined" :empty="t('health.noRecord')"
            :note="overview.sleep.count ? t('health.nights', { n: overview.sleep.count }) : undefined"
          />
          <Stat
            :label="t('health.weekExercise')" :value="overview.exercise.count ? formatMinutes(overview.exercise.total) : undefined" :empty="t('health.noRecord')"
            :note="overview.exercise.count ? t('health.times', { n: overview.exercise.count }) : undefined"
          />
        </div>
        <TrendChart :label="t('health.weightTrend')" :points="trend('weight')" :format-value="valueText('weight')" :format-date="formatDate" />
      </Panel>

      <Panel :title="t('health.activities')" :aria-busy="data.date !== shownDate">
        <template #actions><AddMenu :label="t('health.planExercise')" :items="[{ label: t('health.planExercise'), run: openSchedule }]" /></template>
        <div class="flex flex-wrap items-center gap-1">
          <PeriodNav
            :label="t('health.shownDate')" :previous-label="t('date.previousDay')" :next-label="t('date.nextDay')" class="max-md:w-full max-md:justify-between"
            @previous="showDate(addDays(shownDate, -1))" @next="showDate(addDays(shownDate, 1))"
          ><DatePicker :model-value="shownDate" plain required :label="t('health.shownDate')" @update:model-value="showDate" /></PeriodNav>
          <Button v-if="shownDate !== data.today" variant="ghost" @click="showDate()">{{ t('home.backToToday') }}</Button>
        </div>
        <div class="grid gap-3 transition-opacity" :class="{ 'pointer-events-none opacity-50': data.date !== shownDate }">
          <TaskProgress :label="t('health.dayProgress')" :completed="completed" :total="activities.length" />
          <RowList v-if="activities.length" :aria-label="formatFullDate(data.date)">
            <HealthActivityRow
              v-for="activity in activities" :key="`${recordKey('health-schedules', activity.scheduleId)}-${activity.originalDate}`" :activity="activity" :change="changeActivity"
              :current="String(activity.scheduleId) === route.query.activity && activity.originalDate === route.query.occurrence"
            />
          </RowList>
          <EmptyState v-else size="sm" :title="t('health.nothingPlanned')" />
        </div>
        <Disclosure v-if="data.schedules.length" :title="t('health.schedules')" :note="String(data.schedules.length)">
          <RowList>
            <Row v-for="schedule in data.schedules" :key="recordKey('health-schedules', schedule.id)" :title="schedule.name">
              <template #meta>
                <span>{{ t(`health.interval.${schedule.intervalDays}`) }}</span>
                <span>{{ schedule.endsOn
                  ? t('health.fromTo', { from: formatDate(schedule.startsOn), to: formatDate(schedule.endsOn) })
                  : schedule.intervalDays ? t('health.from', { date: formatDate(schedule.startsOn) }) : formatDate(schedule.startsOn) }}</span>
              </template>
              <template #actions><RowActions :name="schedule.name" :items="scheduleActions(schedule)" /></template>
            </Row>
          </RowList>
        </Disclosure>
        <DatePopover
          v-if="endingSchedule" v-model:anchor="ending" clearable :label="t('health.setEnd')" :date="endingSchedule.endsOn" :min="endingSchedule.startsOn"
          @pick="setEnd"
        />
      </Panel>

      <Panel :title="t('health.records')">
        <template #actions><AddMenu :label="t('health.newRecord')" :items="[{ label: t('health.newRecord'), run: () => openRecord() }]" /></template>
        <EmptyState v-if="!data.records.length" icon="health" :title="t('health.none')" :description="t('health.noneHint')">
          <Button variant="primary" icon="plus" @click="openRecord()">{{ t('health.newRecord') }}</Button>
        </EmptyState>
        <template v-else>
          <div><SegmentedControl v-model="filter" :label="t('health.filter')" :options="filterOptions" /></div>
          <TrendChart
            v-if="filter === 'all' || filter === 'sleep'" :label="t('health.sleepTrend')" :points="trend('sleep')" :format-value="valueText('sleep')" :format-date="formatDate"
          />
          <RowList v-if="history.length" :aria-label="t('health.records')">
            <Row v-for="record in history.slice(0, limit)" :key="record.id === null ? `${record.scheduleId}-${record.originalDate}` : recordKey('health-records', record.id)" :title="recordName(record)">
              <template #meta><time :datetime="record.date">{{ formatDate(record.date) }}</time></template>
              <template #trailing><span class="font-medium tabular-nums">{{ valueText(record.kind)(record.value) }}</span></template>
              <template #actions>
                <RowActions
                  :name="t('health.recordOf', { name: recordName(record), date: formatDate(record.date) })" :items="[
                    { label: t('health.editRecord'), icon: 'edit', run: () => openRecord(record) },
                    { label: t(record.id === null ? 'health.deleteResult' : 'common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeRecord(record, anchor) },
                  ]"
                />
              </template>
            </Row>
          </RowList>
          <EmptyState v-else size="sm" :title="t('health.noneOfKind')" />
          <div v-if="history.length > limit" class="flex justify-center"><Button variant="ghost" @click="limit += pageSize">{{ t('health.showMore', { n: history.length - limit }) }}</Button></div>
        </template>
      </Panel>

      <FormDialog
        :open="Boolean(scheduleForm.draft)" :title="t('health.planExercise')" :submit-label="t('health.saveSchedule')" :error="scheduleForm.error"
        @submit="submitSchedule" @close="scheduleForm.close()"
      >
        <template v-if="scheduleForm.draft">
          <Field :label="t('health.exerciseName')"><Input v-model="scheduleForm.draft.name" maxlength="200" required autofocus /></Field>
          <Field :label="t('health.repeat')" group><SegmentedControl v-model="scheduleForm.draft.intervalDays" :label="t('health.repeat')" :options="intervalOptions" /></Field>
          <div class="grid gap-3 md:grid-cols-2">
            <Field :label="t(scheduleForm.draft.intervalDays ? 'health.startsOn' : 'health.onDate')"><DatePicker v-model="scheduleForm.draft.startsOn" required :shortcuts="scheduleShortcuts()" /></Field>
            <Field v-if="scheduleForm.draft.intervalDays" :label="t('health.endsOn')" optional><DatePicker v-model="scheduleForm.draft.endsOn" :min="scheduleForm.draft.startsOn" /></Field>
          </div>
        </template>
      </FormDialog>
      <FormDialog
        :open="Boolean(recordForm.draft)" :title="t(recordForm.draft?.original ? 'health.editRecord' : 'health.newRecord')" :submit-label="t('health.saveRecord')"
        :error="recordForm.error" @submit="submitRecord" @close="recordForm.close()"
      >
        <template v-if="recordForm.draft">
          <!-- What a record measures cannot change afterwards. -->
          <Field v-if="!recordForm.draft.original" :label="t('health.kindLabel')" group>
            <SegmentedControl :model-value="recordForm.draft.kind" :label="t('health.kindLabel')" :options="kindOptions" @update:model-value="setKind" />
          </Field>
          <Field v-if="recordForm.draft.kind === 'exercise'" :label="t('health.exerciseName')">
            <Input v-model="recordForm.draft.name" maxlength="200" :readonly="Boolean(recordForm.draft.original?.scheduleId)" required />
          </Field>
          <div class="grid gap-3 md:grid-cols-2">
            <Field v-if="recordForm.draft.kind === 'weight'" key="weight" :label="t('health.weight')"><Input v-model="recordForm.draft.value" type="number" min="0.01" max="1000" step="0.01" required autofocus inputmode="decimal" /></Field>
            <Field v-else-if="recordForm.draft.kind === 'sleep'" key="sleep" :label="t('health.sleepTime')" group><DurationInput v-model="recordForm.draft.value" required /></Field>
            <Field v-else key="exercise" :label="t('health.minutes')"><Input v-model="recordForm.draft.value" type="number" min="1" max="1440" step="1" required inputmode="numeric" /></Field>
            <Field :label="t('health.date')"><DatePicker v-model="recordForm.draft.date" required :shortcuts="recordShortcuts()" /></Field>
          </div>
        </template>
      </FormDialog>
    </template>
  </AsyncContent>
</template>

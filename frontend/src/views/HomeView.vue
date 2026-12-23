<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, useTemplateRef } from 'vue'
import { addAction, readTodayActions } from '@/api'
import type { Action } from '@/api'
import ActionRow from '@/components/ActionRow.vue'
import HealthActivityRow from '@/components/HealthActivityRow.vue'
import HomeSourceLink from '@/components/HomeSourceLink.vue'
import HomeSummaries from '@/components/HomeSummaries.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button } from '@/components/ui/button'
import { DatePicker } from '@/components/ui/date-picker'
import { EmptyState } from '@/components/ui/empty-state'
import { Icon } from '@/components/ui/icon'
import { Input } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { PeriodNav } from '@/components/ui/period-nav'
import { Progress } from '@/components/ui/progress'
import { Row } from '@/components/ui/row'
import { toast } from '@/components/ui/toast'
import { put, useRecords } from '@/composables/records'
import { putActivity } from '@/health'
import type { HealthActivity } from '@/health'
import { clearDailyPlanOrigin, readDailyPlanOrigin, restoreDailyPlanOrigin } from '@/home-source'
import { t } from '@/i18n'
import { addDays, formatFullDate, monthName } from '@/i18n/format'
import { newId, recordKey } from '@/new-records'
import { useQuickCreate } from '@/quick-create'
import { wealthMonthLink } from '@/wealth'

const returnOrigin = readDailyPlanOrigin()
let restoreOrigin = Boolean(returnOrigin)
const selectedDate = ref(returnOrigin?.date)
const records = useRecords(() => readTodayActions(selectedDate.value), { immediate: false })
const { data: day, loadError, load, apply } = records
const draft = ref('')
const saveError = ref('')
const saveNotice = ref('')
const composer = useTemplateRef('composer')
const composerField = useTemplateRef('composer-field')
let lastVisibleDay = new Date().toDateString()
let summariesSettled = false
let left = false

const shownDate = computed(() => selectedDate.value ?? day.value?.today ?? '')
const loading = computed(() => !loadError.value && day.value?.date !== shownDate.value)
// An action that was moved to another day leaves this one.
const actions = computed(() => day.value?.actions.filter(({ date }) => date === day.value!.date) ?? [])
const completedCount = computed(
  () => actions.value.filter((action) => action.completed).length
    + Number(day.value?.wealthReview?.completed ?? false)
    + (day.value?.healthActivities?.filter((activity) => activity.minutes !== null).length ?? 0),
)
const totalCount = computed(() => actions.value.length + Number(Boolean(day.value?.wealthReview)) + (day.value?.healthActivities?.length ?? 0))

function activityTarget(activity: HealthActivity) {
  return `daily-activity-${activity.scheduleId}-${activity.originalDate}`
}

async function restoreOriginWhenReady() {
  if (!returnOrigin || !restoreOrigin || !day.value || loading.value || loadError.value || (!selectedDate.value && !summariesSettled)) return
  restoreOrigin = false
  await nextTick()
  restoreDailyPlanOrigin(returnOrigin)
}

function summariesLoaded() {
  summariesSettled = true
  void restoreOriginWhenReady()
}

async function loadDay() {
  const loaded = load()
  void restoreOriginWhenReady() // The day as it was before is there at once.
  await loaded
  void restoreOriginWhenReady()
}

function showDate(date?: string | null) {
  restoreOrigin = false
  clearDailyPlanOrigin()
  selectedDate.value = !date || date === day.value?.today ? undefined : date
  return loadDay()
}

useQuickCreate('home',
  () => Boolean(day.value && !loading.value && !loadError.value),
  async () => {
    if (selectedDate.value) await showDate()
    await nextTick()
    composerField.value?.focus()
    composer.value?.scrollIntoView({ block: 'center', behavior: 'instant' })
  },
)

async function submitAction() {
  const title = draft.value.trim()
  if (!day.value || !title) return

  const added: Action = { id: newId(), title, date: day.value.date, completed: false }
  draft.value = ''
  saveError.value = ''
  saveNotice.value = ''
  try {
    await apply(async () => {
      await addAction(added.id, title)
      saveNotice.value = t('home.added', { title })
    }, (all) => put(all.actions, added))
  } catch (error) {
    const message = t('home.addFailed', { title, reason: (error as Error).message })
    if (left) return toast(message, { error: true })
    if (!draft.value.trim()) draft.value = title
    saveError.value = message
  }
}

function changeActivity(work: () => Promise<unknown>, after: HealthActivity) {
  return apply(work, ({ date, healthActivities }) => putActivity(healthActivities ?? [], after, date))
}

function refreshAfterDayChange() {
  const localDay = new Date().toDateString()
  if (document.visibilityState === 'visible' && localDay !== lastVisibleDay) {
    lastVisibleDay = localDay
    if (!selectedDate.value) void loadDay()
  }
}

let dateCheck: number
onMounted(() => {
  void loadDay()
  dateCheck = window.setInterval(refreshAfterDayChange, 30_000)
  document.addEventListener('visibilitychange', refreshAfterDayChange)
})
onUnmounted(() => {
  left = true
  window.clearInterval(dateCheck)
  document.removeEventListener('visibilitychange', refreshAfterDayChange)
})
</script>

<template>
  <div class="grid gap-4 max-md:gap-3">
    <PageHeader :title="t(selectedDate ? 'home.dailyPlan' : 'home.todayPlan')">
      <template v-if="day" #eyebrow><time :datetime="shownDate">{{ formatFullDate(shownDate) }}</time></template>
      <template v-if="day">
        <Button v-if="selectedDate" variant="ghost" @click="showDate()">{{ t('home.backToToday') }}</Button>
        <PeriodNav
          :label="t('home.date')" :previous-label="t('date.previousDay')" :next-label="t('date.nextDay')" class="max-md:w-full max-md:justify-between"
          @previous="showDate(addDays(shownDate, -1))" @next="showDate(addDays(shownDate, 1))"
        ><DatePicker :model-value="shownDate" plain required :label="t('home.date')" @update:model-value="showDate" /></PeriodNav>
      </template>
    </PageHeader>

    <Panel :title="t('home.actions')" :note="totalCount ? `${completedCount} / ${totalCount}` : undefined" :aria-busy="loading">
      <template v-if="!selectedDate" #actions>
        <div class="flex max-md:hidden">
          <Button variant="ghost" size="sm" icon="repeat" :to="{ name: 'practice', query: { record: 'new' } }">{{ t('home.recordPractice') }}</Button>
          <Button variant="ghost" size="sm" icon="health" :to="{ name: 'health', query: { record: 'new' } }">{{ t('home.recordHealth') }}</Button>
        </div>
      </template>
      <AsyncContent :ready="Boolean(day) && !loadError" :error="loadError" @retry="loadDay">
        <template v-if="day">
          <Progress
            v-if="totalCount" :label="t('home.progress')" :value="completedCount" :max="totalCount"
            :text="t('progress.done', { completed: completedCount, total: totalCount })"
          />
          <form v-if="!selectedDate" ref="composer" class="relative" :aria-label="t('quickCreate.action')" @submit.prevent="submitAction">
            <Icon name="plus" class="pointer-events-none absolute inset-y-0 left-2 my-auto text-faint-foreground" />
            <Input
              ref="composer-field" v-model="draft" size="lg" class="rounded-full pr-16 pl-6" maxlength="200" enterkeyhint="done"
              :aria-label="t('action.name')" :placeholder="t('home.composer')"
            />
            <Button v-if="draft.trim()" type="submit" variant="primary" size="sm" class="absolute top-1 right-1 h-6 animate-fade-in">{{ t('home.add') }}</Button>
          </form>
          <p v-if="saveError" class="text-destructive" role="alert">{{ saveError }}</p>
          <p class="sr-only" role="status">{{ saveNotice }}</p>

          <TransitionGroup
            v-if="totalCount" :key="day.date" tag="ul" class="row-list relative transition-opacity" :class="{ 'pointer-events-none opacity-50': day.date !== shownDate }"
            enter-active-class="animate-row-in" leave-active-class="absolute inset-x-0 opacity-0 transition-opacity" move-class="transition-transform duration-(--duration-pop) ease-glide"
          >
            <Row
              v-if="day.wealthReview" id="daily-wealth" key="wealth" tabindex="-1"
              :title="t('home.wealthReview', { month: monthName(day.wealthReview.month) })" :done="day.wealthReview.completed"
            >
              <template #meta>
                <HomeSourceLink id="daily-source-wealth" :label="t('nav.wealth')" :to="wealthMonthLink(day.wealthReview.month)" :plan-date="selectedDate" />
              </template>
              <template #leading><span class="grid size-4 place-items-center text-muted-foreground"><Icon name="wallet" /></span></template>
              <template v-if="!day.wealthReview.completed" #trailing>
                <Button size="sm" :to="wealthMonthLink(day.wealthReview.month)">{{ t('home.openReview') }}</Button>
              </template>
            </Row>
            <ActionRow
              v-for="action in actions" :id="`daily-action-${action.id}`" :key="recordKey('actions', action.id)" :records="records" :action="action" tabindex="-1"
              can-edit-source return-to-plan :plan-date="selectedDate"
            />
            <HealthActivityRow
              v-for="activity in day.healthActivities" :id="activityTarget(activity)" :key="`${activity.scheduleId}-${activity.originalDate}`" :activity="activity" :change="changeActivity" tabindex="-1"
              show-link return-to-plan :plan-date="selectedDate"
            />
          </TransitionGroup>
          <EmptyState v-else icon="check" :title="t(selectedDate ? 'home.emptyDay' : 'home.emptyToday')" :description="selectedDate ? undefined : t('home.emptyTodayHint')" />
        </template>
      </AsyncContent>
    </Panel>
    <HomeSummaries v-if="!selectedDate" @settled="summariesLoaded" />
  </div>
</template>

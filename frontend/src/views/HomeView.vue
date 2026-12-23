<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, useTemplateRef } from 'vue'
import { addAction, readTodayActions } from '@/api'
import type { Action, DailyActions } from '@/api'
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
import type { HealthActivity } from '@/health'
import { clearDailyPlanOrigin, readDailyPlanOrigin, restoreDailyPlanOrigin } from '@/home-source'
import { t } from '@/i18n'
import { addDays, formatFullDate, knowToday, monthName } from '@/i18n/format'
import { useQuickCreate } from '@/quick-create'
import { wealthMonthLink } from '@/wealth'

const returnOrigin = readDailyPlanOrigin()
let restoreOrigin = Boolean(returnOrigin)
const day = ref<DailyActions>()
const selectedDate = ref(returnOrigin?.date)
const draft = ref('')
const loading = ref(true)
const loadError = ref('')
const saveError = ref('')
const saveNotice = ref('')
const composer = useTemplateRef('composer')
const composerField = useTemplateRef('composer-field')
// The day the server calls today; it is what the daily plan opens with.
const today = ref('')
let lastVisibleDay = new Date().toDateString()
let readSequence = 0
let summariesSettled = false
// A new action shows at once with a negative id, until its save gives the real one.
let nextAddingId = -1

const completedCount = computed(
  () => (day.value?.actions.filter((action) => action.completed).length ?? 0)
    + Number(day.value?.wealthReview?.completed ?? false)
    + (day.value?.healthActivities?.filter((activity) => activity.minutes !== null).length ?? 0),
)
const totalCount = computed(() => (day.value?.actions.length ?? 0) + Number(Boolean(day.value?.wealthReview))
  + (day.value?.healthActivities?.length ?? 0))

const shownDate = computed(() => selectedDate.value ?? day.value?.date ?? '')

function activityTarget(activity: HealthActivity) {
  return `daily-activity-${activity.scheduleId}-${activity.originalDate}`
}

async function restoreOriginWhenReady() {
  if (!returnOrigin || !restoreOrigin || loading.value || loadError.value || (!selectedDate.value && !summariesSettled)) return
  restoreOrigin = false
  const read = readSequence
  await nextTick()
  if (read === readSequence) restoreDailyPlanOrigin(returnOrigin)
}

function summariesLoaded() {
  summariesSettled = true
  void restoreOriginWhenReady()
}

async function loadDay() {
  const read = ++readSequence
  const reading = readTodayActions(selectedDate.value)
  // Reopening the home page shows the day as it was at once; the latest replaces it when it arrives.
  const showLast = !day.value && reading.last !== undefined
  if (showLast) {
    day.value = reading.last
    if (!selectedDate.value) today.value = reading.last!.date
  }
  loading.value = !showLast
  loadError.value = ''
  if (showLast) void restoreOriginWhenReady()

  try {
    const latest = await reading
    if (read === readSequence) {
      day.value = latest
      if (!selectedDate.value) knowToday(today.value = latest.date)
    }
  } catch (error) {
    if (read === readSequence) loadError.value = (error as Error).message
  } finally {
    if (read === readSequence) loading.value = false
  }

  if (read === readSequence) void restoreOriginWhenReady()
}

function showDate(date?: string | null) {
  restoreOrigin = false
  clearDailyPlanOrigin()
  selectedDate.value = !date || date === today.value ? undefined : date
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

  const adding: Action = { id: nextAddingId--, title, date: day.value.date, completed: false }
  day.value.actions.push(adding)
  draft.value = ''
  saveError.value = ''
  saveNotice.value = ''
  try {
    const action = await addAction(title)
    saveNotice.value = t('home.added', { title: action.title })
    if (action.date === adding.date) replaceAdding(adding.id, action)
    else void loadDay() // Saved after midnight, it belongs to the new day.
  } catch (error) {
    replaceAdding(adding.id)
    if (!draft.value.trim()) draft.value = title
    saveError.value = t('home.addFailed', { title, reason: (error as Error).message })
  }
}

// The saved action stays in the row that stood for it, so that nothing leaves and comes in.
const rowKeys = new Map<number, number>()

// Swaps the row shown while an action was being added for the saved one, or removes it. A day read again meanwhile
// no longer has that row and needs neither: the read waited for the save.
function replaceAdding(id: number, saved?: Action) {
  const actions = day.value?.actions ?? []
  const index = actions.findIndex((action) => action.id === id)
  if (saved) rowKeys.set(saved.id, id)
  if (index !== -1) actions.splice(index, 1, ...(saved ? [saved] : []))
}

function replaceAction(updated: Action) {
  if (!day.value) return
  const index = day.value.actions.findIndex((action) => action.id === updated.id)
  // Back on this day: its new date was undone.
  if (index === -1) {
    if (updated.date === day.value.date) day.value.actions.push(updated)
  } else if (updated.date === day.value.date) day.value.actions[index] = updated
  else day.value.actions.splice(index, 1)
}

function removeAction(id: number) {
  if (day.value) day.value.actions = day.value.actions.filter((action) => action.id !== id)
}

function replaceHealthActivity(updated: HealthActivity) {
  const activities = day.value?.healthActivities
  if (!activities || !day.value) return
  const index = activities.findIndex((activity) =>
    activity.scheduleId === updated.scheduleId && activity.originalDate === updated.originalDate,
  )
  if (index === -1) {
    if (!updated.cancelled && updated.date === day.value.date) activities.push(updated)
  } else if (!updated.cancelled && updated.date === day.value.date) activities[index] = updated
  else activities.splice(index, 1)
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
              v-for="action in day.actions" :id="`daily-action-${action.id}`" :key="rowKeys.get(action.id) ?? action.id" :action="action" tabindex="-1"
              can-edit-source return-to-plan :plan-date="selectedDate" :adding="action.id < 0" @updated="replaceAction" @deleted="removeAction"
            />
            <HealthActivityRow
              v-for="activity in day.healthActivities" :id="activityTarget(activity)" :key="`${activity.scheduleId}-${activity.originalDate}`" :activity="activity" tabindex="-1"
              show-link return-to-plan :plan-date="selectedDate" @updated="replaceHealthActivity"
            />
          </TransitionGroup>
          <EmptyState v-else icon="check" :title="t(selectedDate ? 'home.emptyDay' : 'home.emptyToday')" :description="selectedDate ? undefined : t('home.emptyTodayHint')" />
        </template>
      </AsyncContent>
    </Panel>
    <HomeSummaries v-if="!selectedDate" @settled="summariesLoaded" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, useTemplateRef } from 'vue'
import { addAction, readTodayActions } from '../api'
import type { Action, DailyActions } from '../api'
import AppIcon from '../components/AppIcon.vue'
import ActionRow from '../components/ActionRow.vue'
import HomeSummaries from '../components/HomeSummaries.vue'
import HomeSourceLink from '../components/HomeSourceLink.vue'
import HealthActivityRow from '../components/HealthActivityRow.vue'
import type { HealthActivity } from '../health'
import { clearDailyPlanOrigin, readDailyPlanOrigin, restoreDailyPlanOrigin } from '../home-source'
import { useQuickCreate } from '../quick-create'
import { monthNumber, wealthMonthLink } from '../wealth'

const returnOrigin = readDailyPlanOrigin()
let restoreOrigin = Boolean(returnOrigin)
const day = ref<DailyActions>()
const selectedDate = ref(returnOrigin?.date)
const draft = ref('')
const hasSummaries = ref(false)
const loading = ref(true)
const loadError = ref('')
const saveError = ref('')
const saveNotice = ref('')
const actionComposer = useTemplateRef<HTMLElement>('action-composer')
let lastVisibleDay = new Date().toDateString()
let readSequence = 0
let summariesSettled = false
// A new action shows at once with a negative id, until its save gives the real one.
let nextAddingId = -1

const dateFormatter = new Intl.DateTimeFormat('zh-CN', {
  dateStyle: 'full',
  timeZone: 'UTC',
})

const formattedDate = computed(() =>
  day.value ? dateFormatter.format(new Date(`${day.value.date}T00:00:00Z`)) : '',
)
const completedCount = computed(
  () => (day.value?.actions.filter((action) => action.completed).length ?? 0)
    + Number(day.value?.wealthReview?.completed ?? false)
    + (day.value?.healthActivities?.filter((activity) => activity.minutes !== null).length ?? 0),
)
const totalCount = computed(() => (day.value?.actions.length ?? 0) + Number(Boolean(day.value?.wealthReview))
  + (day.value?.healthActivities?.length ?? 0))

const progressLabel = computed(() => selectedDate.value ? '每日事项完成进度' : '今日事项完成进度')
const progressText = computed(() => totalCount.value
  ? `已完成 ${completedCount.value} / ${totalCount.value} 项`
  : selectedDate.value ? '这一天还没有事项。' : '今天还没有事项。')

function activityTarget(activity: HealthActivity) {
  return `daily-activity-${activity.scheduleId}-${activity.originalDate}`
}

function focusDashboardTarget(id: string) {
  const target = document.getElementById(id)
  target?.focus({ preventScroll: true })
  target?.scrollIntoView({ block: 'start' })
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
  if (showLast) day.value = reading.last
  loading.value = !showLast
  loadError.value = ''
  if (showLast) void restoreOriginWhenReady()

  try {
    const latest = await reading
    if (read === readSequence) day.value = latest
  } catch (error) {
    if (read === readSequence) loadError.value = (error as Error).message
  } finally {
    if (read === readSequence) loading.value = false
  }

  if (read === readSequence) void restoreOriginWhenReady()
}

function changeDate(event: Event) {
  restoreOrigin = false
  clearDailyPlanOrigin()
  const date = (event.target as HTMLInputElement).value
  selectedDate.value = date || undefined
  void loadDay()
}

function returnToToday() {
  restoreOrigin = false
  clearDailyPlanOrigin()
  selectedDate.value = undefined
  return loadDay()
}

useQuickCreate('home',
  () => Boolean(day.value && !loading.value && !loadError.value),
  () => selectedDate.value ? returnToToday() : undefined,
  actionComposer,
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
    saveNotice.value = `已添加「${action.title}」。`
    if (action.date === adding.date) replaceAdding(adding.id, action)
    else void loadDay() // Saved after midnight, it belongs to the new day.
  } catch (error) {
    replaceAdding(adding.id)
    if (!draft.value.trim()) draft.value = title
    saveError.value = `「${title}」${(error as Error).message}`
  }
}

// Swaps the row shown while an action was being added for the saved one, or removes it. A day read again meanwhile
// no longer has that row and needs neither: the read waited for the save.
function replaceAdding(id: number, saved?: Action) {
  const actions = day.value?.actions ?? []
  const index = actions.findIndex((action) => action.id === id)
  if (index !== -1) actions.splice(index, 1, ...(saved ? [saved] : []))
}

function replaceAction(updated: Action) {
  if (!day.value) return
  const index = day.value.actions.findIndex((action) => action.id === updated.id)
  if (index === -1) return
  if (updated.date === day.value.date) day.value.actions[index] = updated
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
  if (index === -1) return
  if (!updated.cancelled && updated.date === day.value.date) activities[index] = updated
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
  <div class="home-dashboard">
    <header class="page-header home-header">
      <div>
        <time v-if="day" :datetime="day.date">{{ formattedDate }}</time>
        <h1>{{ selectedDate ? '每日计划' : '今日计划' }}</h1>
      </div>
      <div v-if="day" class="home-date-controls">
        <label>
          <span class="date-label">查看日期</span>
          <input type="date" :value="selectedDate ?? day.date" @change="changeDate" />
        </label>
        <button v-if="selectedDate" class="ghost-button" type="button" @click="returnToToday">
          返回今天
        </button>
        <button
          v-else-if="hasSummaries" class="ghost-button home-jump" type="button"
          aria-controls="home-module-summary" @click="focusDashboardTarget('home-module-summary')"
        >
          板块入口 <AppIcon name="chevronDown" />
        </button>
      </div>
    </header>

    <p v-if="loading" class="loading" role="status">正在读取计划…</p>
    <div v-if="loadError" class="load-error">
      <p class="error-message" role="alert">{{ loadError }}</p>
      <button type="button" class="secondary-button" :disabled="loading" @click="loadDay">
        重新加载
      </button>
    </div>

    <section v-if="day && !loading && !loadError" class="panel day-panel" :aria-label="selectedDate ? '每日事项' : '今日事项'">
      <div class="section-heading">
        <div class="day-heading">
          <h2>事项</h2>
          <span v-if="totalCount" class="section-count">{{ completedCount }} / {{ totalCount }}</span>
        </div>
        <div v-if="!selectedDate" class="day-shortcuts">
          <RouterLink class="link-action" :to="{ name: 'practice', query: { record: 'new' } }">
            <AppIcon name="repeat" />记一次练习
          </RouterLink>
          <RouterLink class="link-action" :to="{ name: 'health', query: { record: 'new' } }">
            <AppIcon name="health" />记健康数据
          </RouterLink>
        </div>
      </div>
      <progress
        class="day-progress" :class="{ 'sr-only': !totalCount }" :aria-label="progressLabel"
        :aria-valuetext="progressText" :value="completedCount" :max="Math.max(totalCount, 1)"
      ></progress>

      <form
        v-if="!selectedDate" ref="action-composer" class="add-form" aria-label="新增事项" tabindex="-1"
        @submit.prevent="submitAction"
      >
        <label for="action-title" class="sr-only">事项名称</label>
        <div class="form-controls">
          <input
            id="action-title"
            v-model="draft"
            type="text"
            maxlength="200"
            autocomplete="off"
            placeholder="接下来要做什么？"
          />
          <button type="submit" class="primary-button" :disabled="loading || Boolean(loadError) || !draft.trim()">
            <AppIcon name="plus" />
            添加事项
          </button>
        </div>
        <p v-if="saveError" class="error-message" role="alert">{{ saveError }}</p>
        <p class="sr-only" role="status">{{ saveNotice }}</p>
      </form>

      <ul v-if="totalCount" class="day-actions">
        <li v-if="day.wealthReview" id="daily-wealth" class="action-row wealth-reminder" tabindex="-1">
          <div>
            <p class="action-title" :class="{ completed: day.wealthReview.completed }">
              {{ monthNumber(day.wealthReview.month) }} 月月底盘点
            </p>
            <p class="action-source">财富管理 · {{ day.wealthReview.completed ? '已完成' : '待完成' }}</p>
          </div>
          <div class="action-buttons">
            <HomeSourceLink
              id="daily-source-wealth" class="link-action" :to="wealthMonthLink(day.wealthReview.month)"
              :plan-date="selectedDate"
            >
              打开月度盘点 <AppIcon name="chevronRight" />
            </HomeSourceLink>
          </div>
        </li>
        <ActionRow
          v-for="action in day.actions"
          :id="`daily-action-${action.id}`"
          :key="action.id"
          :action="action"
          tabindex="-1"
          can-edit-source
          return-to-plan
          :plan-date="selectedDate"
          :adding="action.id < 0"
          @updated="replaceAction"
          @deleted="removeAction"
        />
        <HealthActivityRow
          v-for="activity in day.healthActivities" :key="`${activity.scheduleId}-${activity.originalDate}`"
          :id="activityTarget(activity)" :activity="activity" tabindex="-1"
          show-link return-to-plan :plan-date="selectedDate" @updated="replaceHealthActivity"
        />
      </ul>
      <p v-else class="empty-action-list">{{ progressText }}</p>
    </section>
    <HomeSummaries v-if="!selectedDate" @availability="hasSummaries = $event" @settled="summariesLoaded" />
  </div>
</template>

<style scoped>
.home-dashboard {
  container-type: inline-size;
}

.home-header {
  align-items: center;
  margin-bottom: var(--space-6);
}

.home-date-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.home-date-controls label {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--muted);
  font-size: var(--text-caption);
  font-weight: 500;
  white-space: nowrap;
}

.home-date-controls input {
  width: auto;
}

/* On wider screens the board entries sit right below the day and in the sidebar, so the jump is only for phones. */
@media (width >= 768px) {
  .home-jump {
    display: none;
  }
}

/* Phones keep the date and the jump on one row; the label stays for assistive technology. */
@media (width < 768px) {
  .home-date-controls :is(input, .ghost-button) {
    min-height: var(--touch-target);
  }

  .date-label {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
}

.day-panel {
  padding: var(--space-6);
}

.day-heading {
  display: flex;
  align-items: baseline;
  gap: var(--space-3);
}

.day-shortcuts {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
  margin-inline-end: calc(var(--space-2) * -1);
}

/* An empty day has nothing to measure: the bar stays for assistive technology only. */
.day-progress:not(.sr-only) {
  display: block;
  width: 100%;
}

.day-panel .add-form {
  margin-top: var(--space-5);
  scroll-margin-top: 80px;
}

.day-panel .add-form:focus {
  outline: none;
}

.day-actions {
  margin: var(--space-2) 0 0;
  padding: 0;
  list-style: none;
}

/* Activities have no checkbox; their titles line up with the titles of the checkable rows. */
.day-actions :deep(.health-action > :first-child) {
  padding-inline-start: calc(22px + var(--space-3));
}

@media (width < 768px) {
  .day-panel {
    padding-inline: var(--space-4);
  }
}

.section-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--space-2) var(--space-3);
  margin-bottom: var(--space-3);
}

.section-heading h2 {
  font-size: var(--heading-size);
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.3;
}

.section-count {
  color: var(--faint);
  font-size: var(--text-caption);
  font-variant-numeric: tabular-nums;
}

.empty-action-list {
  margin-top: var(--space-4);
  color: var(--faint);
  font-size: var(--text-small);
}

.form-controls {
  display: flex;
  align-items: stretch;
  gap: var(--space-2);
}

.form-controls input {
  flex: 1;
  width: 100%;
  min-width: 0;
}

.day-panel .form-controls :is(input, .primary-button) {
  min-height: 48px;
}

.day-panel .form-controls input {
  padding-inline: var(--space-4);
  border-radius: var(--radius-lg);
  font-size: 15px;
}

.day-panel .form-controls .primary-button {
  padding-inline: var(--space-5);
}

#action-title, .home-dashboard :deep(.action-row) {
  scroll-margin-top: 80px;
}

@media (pointer: coarse) {
  .home-dashboard :is(.home-date-controls input, .home-date-controls button, .add-form .primary-button, .day-shortcuts .link-action) {
    min-height: 44px;
  }
}

.wealth-reminder {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-2);
}

@container (max-width: 560px) {
  .form-controls {
    flex-wrap: wrap;
  }

  .form-controls input {
    flex-basis: 100%;
  }
}
</style>

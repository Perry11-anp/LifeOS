<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, useTemplateRef } from 'vue'
import { addAction, readTodayActions } from '../api'
import type { Action, DailyActions } from '../api'
import AppIcon from '../components/AppIcon.vue'
import ActionRow from '../components/ActionRow.vue'
import HomeSummaries from '../components/HomeSummaries.vue'
import HomeSourceLink from '../components/HomeSourceLink.vue'
import HealthActivityRow from '../components/HealthActivityRow.vue'
import TaskProgress from '../components/TaskProgress.vue'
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
const saving = ref(false)
const saveError = ref('')
const saveNotice = ref('')
const actionComposer = useTemplateRef<HTMLElement>('action-composer')
let lastVisibleDay = new Date().toDateString()
let readSequence = 0
let summariesSettled = false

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

const pendingItem = computed(() => {
  const review = day.value?.wealthReview
  if (review && !review.completed) {
    return { title: `${monthNumber(review.month)} 月月底盘点`, target: 'daily-wealth' }
  }
  const action = day.value?.actions.find((item) => !item.completed)
  if (action) return { title: action.title, target: `daily-action-${action.id}` }
  const activity = day.value?.healthActivities?.find((item) => item.minutes === null)
  if (activity) return { title: activity.name, target: activityTarget(activity) }
})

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
  loading.value = true
  loadError.value = ''

  try {
    const latest = await readTodayActions(selectedDate.value)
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
  if (saving.value || !day.value || !title) return

  saving.value = true
  saveError.value = ''
  saveNotice.value = ''
  try {
    const action = await addAction(title)
    draft.value = ''
    saveNotice.value = `已添加「${action.title}」。`
    if (day.value.date === action.date) {
      day.value.actions.push(action)
    } else {
      day.value = { date: action.date, actions: [action] }
      await loadDay()
    }
  } catch (error) {
    saveError.value = (error as Error).message
  } finally {
    saving.value = false
  }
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
          查看日期
          <input type="date" :value="selectedDate ?? day.date" :disabled="loading || saving" @change="changeDate" />
        </label>
        <button v-if="selectedDate" class="ghost-button" type="button" @click="returnToToday">
          返回今天
        </button>
        <button
          v-else-if="hasSummaries" class="ghost-button" type="button"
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

    <div v-if="day && !loading && !loadError" class="home-bento">
      <section v-if="!loading && !loadError" class="panel day-panel" :aria-label="selectedDate ? '每日事项' : '今日事项'">
        <div class="action-list">
          <div class="section-heading">
            <h2>事项</h2>
            <span v-if="totalCount" class="section-count">{{ completedCount }} / {{ totalCount }}</span>
          </div>
          <ul v-if="totalCount">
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
              @updated="replaceAction"
              @deleted="removeAction"
            />
            <HealthActivityRow
              v-for="activity in day.healthActivities" :key="`${activity.scheduleId}-${activity.originalDate}`"
              :id="activityTarget(activity)" :activity="activity" tabindex="-1"
              show-link return-to-plan :plan-date="selectedDate" @updated="replaceHealthActivity"
            />
          </ul>
          <p v-else class="empty-action-list">暂无事项记录</p>
        </div>
      </section>

      <section class="home-overview" aria-label="事项概览">
        <div class="overview-card overview-progress">
          <TaskProgress
            variant="ring" :label="selectedDate ? '每日事项完成进度' : '今日事项完成进度'"
            :completed="completedCount" :total="totalCount"
            :empty="selectedDate ? '这一天还没有事项。' : '今天还没有事项。'"
          />
        </div>
        <div class="overview-card overview-next">
          <h2>{{ selectedDate ? '待完成事项' : '下一件事' }}</h2>
          <p class="next-item-title">{{ pendingItem?.title ?? (totalCount ? '所有事项已完成' : '暂无待办') }}</p>
          <div v-if="pendingItem || !selectedDate" class="overview-actions">
            <button v-if="pendingItem" type="button" class="link-action" @click="focusDashboardTarget(pendingItem.target)">
              查看事项 <AppIcon name="chevronDown" />
            </button>
            <button v-if="!selectedDate" type="button" class="link-action" @click="focusDashboardTarget('action-title')">
              新增事项 <AppIcon name="chevronDown" />
            </button>
          </div>
        </div>
      </section>

      <section
        v-if="!selectedDate" ref="action-composer" class="panel home-shortcuts" aria-labelledby="home-shortcuts" tabindex="-1"
      >
        <form class="add-form" @submit.prevent="submitAction">
          <div class="section-heading">
            <h2 id="home-shortcuts">快捷操作</h2>
          </div>
          <label for="action-title">事项名称</label>
          <div class="form-controls">
            <input
              id="action-title"
              v-model="draft"
              type="text"
              maxlength="200"
              autocomplete="off"
              placeholder="接下来要做什么？"
              :readonly="saving"
            />
            <button type="submit" class="primary-button" :disabled="saving || loading || Boolean(loadError) || !draft.trim()">
              <AppIcon name="plus" />
              {{ saving ? '正在添加…' : '添加事项' }}
            </button>
          </div>
          <p v-if="saveError" class="error-message" role="alert">{{ saveError }}</p>
          <p class="sr-only" role="status">{{ saveNotice }}</p>
          <div class="planning-controls">
            <RouterLink class="link-action" :to="{ name: 'practice', query: { record: 'new' } }">
              <AppIcon name="repeat" />记一次练习
            </RouterLink>
            <RouterLink class="link-action" :to="{ name: 'health', query: { record: 'new' } }">
              <AppIcon name="health" />记健康数据
            </RouterLink>
          </div>
        </form>
      </section>
    </div>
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
  min-height: 36px;
  padding: 4px 8px;
}

.home-date-controls .ghost-button {
  min-height: 36px;
  padding-inline: var(--space-2);
}

@media (width < 768px) {
  .home-date-controls :is(input, .ghost-button) {
    min-height: var(--touch-target);
  }
}

.home-bento {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  align-items: stretch;
  gap: var(--space-4);
}

.day-panel {
  grid-column: span 8;
  grid-row: span 2;
}

.home-overview {
  display: grid;
  grid-column: span 4;
  gap: var(--space-4);
}

.home-shortcuts {
  grid-column: span 4;
}

.overview-card {
  display: grid;
  align-content: space-between;
  gap: var(--space-3);
  min-width: 0;
  padding: var(--space-6);
  border: 1px solid var(--line);
  border-radius: var(--radius-panel);
  background: var(--surface);
  box-shadow: var(--shadow-panel);
}

.overview-next h2 {
  color: var(--muted);
  font-size: var(--text-caption);
  font-weight: 500;
}

.next-item-title {
  overflow: hidden;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow-wrap: anywhere;
  font-size: var(--subheading-size);
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.35;
}

.overview-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
  margin-inline-start: calc(var(--space-2) * -1);
}

.overview-actions .link-action {
  border: 0;
  background: transparent;
}

.day-panel .action-list {
  padding: var(--space-6);
}

@media (width < 768px) {
  .day-panel .action-list {
    padding-inline: var(--space-4);
  }
}

.section-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}

.section-heading h2 {
  font-size: var(--heading-size);
  font-weight: 600;
  line-height: 1.3;
}

.section-count {
  color: var(--faint);
  font-size: var(--text-caption);
  font-variant-numeric: tabular-nums;
}

.empty-action-list {
  margin-top: var(--space-2);
  color: var(--faint);
  font-size: var(--text-small);
}

.home-shortcuts h2 {
  font-size: var(--heading-size);
  font-weight: 600;
  line-height: 1.3;
}

.home-shortcuts label {
  display: block;
  margin: var(--space-4) 0 var(--space-2);
  color: var(--muted);
  font-size: var(--text-caption);
  font-weight: 500;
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

.home-shortcuts .planning-controls {
  gap: var(--space-1);
  margin-top: var(--space-3);
  margin-inline-start: calc(var(--space-2) * -1);
}

#action-title, .home-dashboard :deep(.action-row) {
  scroll-margin-top: 80px;
}

@media (pointer: coarse) {
  .home-dashboard :is(.overview-actions button, .home-date-controls input, .home-date-controls button, .home-shortcuts .primary-button) {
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

@container (max-width: 900px) {
  .home-bento {
    grid-template-columns: minmax(0, 1fr);
  }

  .day-panel,
  .home-overview,
  .home-shortcuts {
    grid-column: 1;
    grid-row: auto;
  }

  .home-overview {
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr));
  }
}

@container (max-width: 680px) {
  .home-overview {
    grid-template-columns: minmax(0, 1fr);
  }

  .form-controls {
    flex-wrap: wrap;
  }

  .form-controls input {
    flex-basis: 100%;
  }
}
</style>

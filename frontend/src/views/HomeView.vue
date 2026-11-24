<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { addAction, readTodayActions } from '../api'
import type { Action, DailyActions } from '../api'
import ActionRow from '../components/ActionRow.vue'
import HomeSummaries from '../components/HomeSummaries.vue'
import HealthActivityRow from '../components/HealthActivityRow.vue'
import TaskProgress from '../components/TaskProgress.vue'
import type { HealthActivity } from '../health'
import { monthNumber, wealthMonthLink } from '../wealth'

const day = ref<DailyActions>()
const selectedDate = ref<string>()
const draft = ref('')
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const saveError = ref('')
const saveNotice = ref('')
let lastVisibleDay = new Date().toDateString()
let readSequence = 0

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
}

function changeDate(event: Event) {
  const date = (event.target as HTMLInputElement).value
  selectedDate.value = date || undefined
  void loadDay()
}

function returnToToday() {
  selectedDate.value = undefined
  void loadDay()
}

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
      <button v-if="selectedDate" class="secondary-button" type="button" @click="returnToToday">
        返回今天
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
    <div class="action-list">
      <h2>事项</h2>
      <TaskProgress
        :label="selectedDate ? '每日事项完成进度' : '今日事项完成进度'"
        :completed="completedCount" :total="totalCount"
        :empty="selectedDate ? '这一天还没有事项。' : '今天还没有事项。'"
      />
      <ul v-if="totalCount">
        <li v-if="day.wealthReview" class="action-row wealth-reminder">
          <div>
            <p class="action-title" :class="{ completed: day.wealthReview.completed }">
              {{ monthNumber(day.wealthReview.month) }} 月月底盘点
            </p>
            <p class="action-source">财富管理 · {{ day.wealthReview.completed ? '已完成' : '待完成' }}</p>
          </div>
          <RouterLink class="text-link" :to="wealthMonthLink(day.wealthReview.month)">打开月度盘点</RouterLink>
        </li>
        <ActionRow
          v-for="action in day.actions"
          :key="action.id"
          :action="action"
          can-edit-source
          @updated="replaceAction"
          @deleted="removeAction"
        />
        <HealthActivityRow
          v-for="activity in day.healthActivities" :key="`${activity.scheduleId}-${activity.originalDate}`"
          :activity="activity" show-link @updated="replaceHealthActivity"
        />
      </ul>
    </div>
  </section>

  <section v-if="day && !selectedDate" class="panel home-shortcuts" aria-labelledby="home-shortcuts">
    <form class="add-form" @submit.prevent="submitAction">
      <h2 id="home-shortcuts">快捷操作</h2>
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
          {{ saving ? '正在添加…' : '添加事项' }}
        </button>
      </div>
      <p v-if="saveError" class="error-message" role="alert">{{ saveError }}</p>
      <p class="sr-only" role="status">{{ saveNotice }}</p>
      <div class="planning-controls">
        <RouterLink class="text-link" :to="{ name: 'practice', query: { record: 'new' } }">记一次练习</RouterLink>
        <RouterLink class="text-link" :to="{ name: 'health', query: { record: 'new' } }">记健康数据</RouterLink>
      </div>
    </form>
  </section>
  <HomeSummaries v-if="!selectedDate" />
</template>

<style scoped>
.day-panel .action-list {
  padding-bottom: var(--space-4);
}

.home-shortcuts h2 {
  font-size: var(--heading-size);
  line-height: 1.35;
}

.home-shortcuts {
  margin-top: var(--space-4);
}

.home-shortcuts h2 {
  margin-bottom: var(--space-3);
}

.home-shortcuts .planning-controls {
  column-gap: var(--space-4);
}

.wealth-reminder {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.wealth-reminder .text-link { margin: 0; }
</style>

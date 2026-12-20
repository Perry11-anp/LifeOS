<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { currentActionLink, saveActionLink } from '../api'
import type { Action } from '../api'
import { actionDetailLink, annualPlanCards, readPlanning } from '../planning'
import type { AnnualGoal, MonthGoal, PlanningData } from '../planning'
import ActionLinkPicker from '../components/ActionLinkPicker.vue'
import AddButton from '../components/AddButton.vue'
import AppIcon from '../components/AppIcon.vue'
import DeleteRecordButton from '../components/DeleteRecordButton.vue'
import RowActions from '../components/RowActions.vue'
import TaskProgress from '../components/TaskProgress.vue'
import AnnualGoalForm from '../components/planning/AnnualGoalForm.vue'
import AnnualMomentLinks from '../components/planning/AnnualMomentLinks.vue'
import MonthGoalForm from '../components/planning/MonthGoalForm.vue'
import MonthPracticeLinks from '../components/planning/MonthPracticeLinks.vue'
import PlanActionForm from '../components/planning/PlanActionForm.vue'
import { focusInitialDashboardRecord } from '../home-source'
import { useQuickCreate } from '../quick-create'

const route = useRoute()
const router = useRouter()
const data = ref<PlanningData>()
const loading = ref(true)
const loadError = ref('')
const yearInput = ref<number>()
const annualForm = ref<'new' | 'edit'>()
const annualComposer = useTemplateRef<HTMLElement>('annual-composer')
const monthForm = ref<'new' | 'edit'>()
const actionForm = ref<number | 'new'>()
const unlinking = ref(false)
const actionError = ref<{ id: number; message: string }>()
let loadAttempt = 0

const requestedYear = computed(() => {
  const year = Number(route.query.year)
  return Number.isInteger(year) && year >= 1 && year <= 9999 ? year : undefined
})
const linkedDream = computed(() => data.value?.dreams.find((dream) => dream.id === Number(route.query.dream)))
const cards = computed(() => data.value ? annualPlanCards(data.value) : [])
const completedGoals = computed(() => cards.value.filter(({ goal }) => goal.completed).length)
const selectedCard = computed(() => {
  const linkedGoalId = data.value?.monthGoals.find((month) => month.id === Number(route.query.month))?.annualGoalId
  const selectedId = linkedGoalId ?? Number(route.query.goal)
  return cards.value.find(({ goal }) => goal.id === selectedId) ?? cards.value[0]
})
const selectedGoal = computed(() => selectedCard.value?.goal)
const monthGoals = computed(() => selectedCard.value?.months ?? [])
const selectedMonthCard = computed(() => monthGoals.value.find(({ month }) => month.id === Number(route.query.month)) ?? monthGoals.value[0])
const selectedMonth = computed(() => selectedMonthCard.value?.month)
const monthActions = computed(() => selectedMonthCard.value?.actions ?? [])
const selectedAction = computed(() => monthActions.value.find((action) => action.id === Number(route.query.action)))
const selectedMonthHeading = useTemplateRef<HTMLElement>('selected-month')
const goalDetail = useTemplateRef<HTMLElement>('goal-detail')
let revealGoal = false
focusInitialDashboardRecord(() =>
  selectedMonth.value && String(selectedMonth.value.id) === route.query.month && !selectedAction.value
    ? selectedMonthHeading.value : null,
)
const defaultActionDate = computed(() => {
  const month = selectedMonth.value?.month
  const today = data.value?.today ?? ''
  return month && !today.startsWith(`${month}-`) ? `${month}-01` : today
})

async function loadPlan(showLast = false) {
  const attempt = ++loadAttempt
  const reading = readPlanning(requestedYear.value)
  // Opening the page or a year shows what it showed before at once; the latest replaces it when it arrives.
  data.value = showLast ? reading.last : undefined
  if (data.value) yearInput.value = data.value.year
  loading.value = !data.value
  loadError.value = ''
  annualForm.value = route.query.new === 'goal' ? 'new' : undefined
  try {
    const planning = await reading
    if (attempt === loadAttempt) {
      data.value = planning
      yearInput.value = planning.year
    }
  } catch (error) {
    if (attempt === loadAttempt) loadError.value = (error as Error).message
  } finally {
    if (attempt === loadAttempt) loading.value = false
  }
}

watch(requestedYear, (year) => {
  if (data.value && data.value.year === (year ?? Number(data.value.today.slice(0, 4)))) return
  void loadPlan(true)
}, { immediate: true })
watch(() => route.query.new, (value) => {
  annualForm.value = value === 'goal' ? 'new' : undefined
})
useQuickCreate('annual-plan', () => Boolean(data.value && !loading.value), () => {
  annualForm.value = 'new'
}, annualComposer)
watch(() => selectedGoal.value?.id, () => {
  monthForm.value = undefined
  actionForm.value = undefined
  if (annualForm.value === 'edit') annualForm.value = undefined
})
watch(() => selectedGoal.value?.id, async () => {
  if (!revealGoal) return
  revealGoal = false
  // Wait a frame so the router's scroll-to-top for the new query has already run.
  await new Promise(requestAnimationFrame)
  scrollToStackedDetail()
}, { flush: 'post' })
watch(() => selectedMonth.value?.id, () => {
  actionForm.value = undefined
  if (monthForm.value === 'edit') monthForm.value = undefined
})
// Immediate, because a page reopened with its earlier data is loaded before this watcher starts.
watch(selectedAction, async (action) => {
  if (!action) return
  await nextTick()
  document.getElementById(`annual-action-${action.id}`)?.scrollIntoView({ block: 'center' })
}, { flush: 'post', immediate: true })

function outcomeText(goal: AnnualGoal) {
  if (goal.target === null) return goal.completed ? '已完成' : '进行中'
  return `${goal.achieved ?? 0}/${goal.target} ${goal.unit ?? ''}`.trim()
}

function outcomePercent(goal: AnnualGoal) {
  if (goal.target === null || goal.target <= 0) return goal.completed ? 100 : 0
  return Math.min(100, Math.round((goal.achieved ?? 0) / goal.target * 100))
}

// When the list and detail are stacked, choosing a goal brings its detail into view.
function scrollToStackedDetail() {
  const detail = goalDetail.value
  const list = detail?.previousElementSibling
  if (!detail || !list || detail.getBoundingClientRect().top < list.getBoundingClientRect().bottom) return
  detail.scrollIntoView({ block: 'start' })
}

async function openGoal(id: number, event: MouseEvent) {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button) return
  annualForm.value = undefined
  if (id !== selectedGoal.value?.id) {
    revealGoal = true
    return
  }
  await nextTick()
  scrollToStackedDetail()
}

async function selectYear() {
  const year = yearInput.value
  if (!year || year === data.value?.year) return
  await router.push({ name: 'annual-plan', query: { year } })
}

async function cancelAnnualForm() {
  annualForm.value = undefined
  if (route.query.new === 'goal') await router.replace({ name: 'annual-plan', query: { year: data.value?.year } })
}

async function annualSaved(goal: AnnualGoal) {
  if (!data.value || data.value.year !== goal.year) return
  const goals = data.value.annualGoals
  const index = goals.findIndex((existing) => existing.id === goal.id)
  if (index === -1) goals.push(goal)
  else goals[index] = goal
  annualForm.value = undefined
  const month = selectedGoal.value?.id === goal.id ? selectedMonth.value?.id : undefined
  await router.replace({ name: 'annual-plan', query: { year: goal.year, goal: goal.id, month } })
}

async function monthSaved(month: MonthGoal) {
  if (!data.value || !data.value.annualGoals.some((goal) => goal.id === month.annualGoalId)) return
  const months = data.value.monthGoals
  const index = months.findIndex((existing) => existing.id === month.id)
  if (index === -1) months.push(month)
  else months[index] = month
  monthForm.value = undefined
  await router.replace({ name: 'annual-plan', query: { year: data.value.year, goal: month.annualGoalId, month: month.id } })
}

function actionSaved(action: Action) {
  if (!data.value || !data.value.monthGoals.some((month) => month.id === action.monthGoalId)) return
  const actions = data.value.actions
  const index = actions.findIndex((existing) => existing.id === action.id)
  if (index === -1) actions.push(action)
  else actions[index] = action
  actionForm.value = undefined
}

function practiceLinkChanged(action: Action) {
  if (!data.value) return
  data.value.actions = data.value.actions.filter((item) => item.id !== action.id)
  if (action.scheduled && data.value.monthGoals.some((month) => month.id === action.monthGoalId)) {
    data.value.actions.push(action)
  }
}

async function planDeleted(level: 'year' | 'month') {
  await router.replace({
    name: 'annual-plan',
    query: { year: data.value?.year, goal: level === 'month' ? selectedGoal.value?.id : undefined },
  })
  await loadPlan()
}

function actionDeleted(id: number) {
  if (data.value) data.value.actions = data.value.actions.filter((action) => action.id !== id)
}

// Unlinking keeps the action on its day as a temporary item, so it simply leaves this month's list.
async function unlinkAction(action: Action) {
  if (unlinking.value) return
  unlinking.value = true
  actionError.value = undefined
  try {
    await saveActionLink(action.id, { kind: 'temporary' }, currentActionLink(action))
    actionDeleted(action.id)
  } catch (cause) {
    actionError.value = { id: action.id, message: (cause as Error).message }
  } finally {
    unlinking.value = false
  }
}
</script>

<template>
  <header class="page-header"><h1>年度计划</h1></header>
  <p v-if="loading" class="loading" role="status">正在读取年度计划…</p>
  <div v-else-if="loadError" class="load-error">
    <p class="error-message" role="alert">{{ loadError }}</p>
    <button type="button" class="secondary-button" @click="loadPlan()">重新加载</button>
  </div>

  <div v-else-if="data" class="annual-plan">
    <div class="planning-view annual-layout" :class="{ 'has-detail': annualForm === 'new' || selectedGoal }">
      <section class="panel planning-panel annual-list" aria-label="年度目标列表">
        <div class="planning-header">
          <h2>{{ data.year }} 年目标</h2>
          <AddButton label="新建年度目标" @click="annualForm = 'new'" />
        </div>
        <form class="planning-controls planning-year" @submit.prevent="selectYear">
          <label for="plan-year">计划年份</label>
          <input id="plan-year" v-model.number="yearInput" type="number" min="1" max="9999" list="plan-years" required />
          <datalist id="plan-years"><option v-for="year in data.years" :key="year" :value="year"></option></datalist>
          <button type="submit" class="secondary-button">切换年份</button>
        </form>
        <TaskProgress
          class="annual-plan-progress"
          label="年度目标完成进度" :completed="completedGoals" :total="cards.length" unit="项目标"
          empty="本年还没有年度目标。"
        />
        <ul v-if="cards.length" class="planning-menu annual-goal-menu">
          <li v-for="{ goal } in cards" :key="goal.id">
            <RouterLink
              :to="{ name: 'annual-plan', query: { year: data.year, goal: goal.id } }"
              :aria-current="annualForm !== 'new' && goal.id === selectedGoal?.id ? 'true' : undefined"
              @click="openGoal(goal.id, $event)"
            >
              <span class="annual-goal-title">{{ goal.title }}</span>
              <span class="planning-meta">
                <template v-if="goal.priority">{{ goal.priority }} · </template>{{ outcomeText(goal) }}
              </span>
              <span class="annual-goal-bar" aria-hidden="true">
                <span :style="{ width: outcomePercent(goal) + '%' }"></span>
              </span>
            </RouterLink>
          </li>
        </ul>
      </section>

      <section
        v-if="annualForm === 'new'" ref="annual-composer" class="panel planning-panel annual-detail" aria-label="新建年度目标" tabindex="-1"
      >
        <h2>新建年度目标</h2>
        <AnnualGoalForm :year="data.year" :dreams="data.dreams" :initial-dream-id="linkedDream?.id" @saved="annualSaved" @cancelled="cancelAnnualForm" />
      </section>

      <section v-else-if="selectedGoal" ref="goal-detail" class="panel planning-panel annual-detail" aria-label="年度目标详情">
        <div class="planning-header">
          <h2>{{ selectedGoal.title }}</h2>
          <div v-if="annualForm !== 'edit'" class="planning-actions">
            <button type="button" class="secondary-button" @click="annualForm = 'edit'">编辑年度目标</button>
            <DeleteRecordButton :key="selectedGoal.id" resource="annual-goals" :id="selectedGoal.id" label="删除年度目标"
              :name="selectedGoal.title" details="下属月目标会一并删除。每日事项、练习和重要时刻会保留，并解除相关关联。"
              @deleted="planDeleted('year')" />
          </div>
        </div>
        <AnnualGoalForm
          v-if="annualForm === 'edit'"
          :key="selectedGoal.id"
          :year="data.year"
          :dreams="data.dreams"
          :goal="selectedGoal"
          @saved="annualSaved"
          @cancelled="cancelAnnualForm"
        />
        <template v-else>
          <dl class="planning-facts">
            <template v-if="selectedGoal.criteria"><dt>达成标准</dt><dd>{{ selectedGoal.criteria }}</dd></template>
            <dt>优先级</dt><dd>{{ selectedGoal.priority || '未设置' }}</dd>
            <dt>年度成果</dt>
            <dd v-if="selectedGoal.target !== null">
              {{ selectedGoal.achieved }}/{{ selectedGoal.target }} {{ selectedGoal.unit }}
              <progress aria-label="年度成果进度" :max="selectedGoal.target" :value="selectedGoal.achieved ?? 0"></progress>
            </dd>
            <dd v-else>
              {{ selectedGoal.completed ? '已完成' : '进行中' }}
              <progress aria-label="年度成果进度" max="1" :value="Number(selectedGoal.completed)"></progress>
            </dd>
            <template v-if="selectedGoal.progress"><dt>阶段成果</dt><dd>{{ selectedGoal.progress }}</dd></template>
          </dl>
          <TaskProgress
            v-if="selectedCard" class="annual-plan-progress"
            label="关联行动进度" v-bind="selectedCard.progress" unit="项行动" empty="还没有关联行动。"
          />
          <RouterLink v-if="selectedGoal.dreamId" class="link-action" :to="{ name: 'dreams', query: { dream: selectedGoal.dreamId } }">
            查看关联理想<AppIcon name="chevronRight" />
          </RouterLink>
          <AnnualMomentLinks :key="selectedGoal.id" :goal="selectedGoal" />

          <section class="planning-subsection" aria-label="月目标">
            <div class="planning-header">
              <h3>月目标</h3>
              <AddButton label="新建月目标" @click="monthForm = 'new'" />
            </div>
            <p v-if="monthGoals.length === 0 && !monthForm" class="planning-empty">还没有月目标。</p>
            <ul v-if="monthGoals.length" class="planning-menu">
              <li v-for="{ month, progress } in monthGoals" :key="month.id">
                <RouterLink
                  :to="{ name: 'annual-plan', query: { year: data.year, goal: selectedGoal.id, month: month.id } }"
                  :aria-current="month.id === selectedMonth?.id ? 'true' : undefined"
                  @click="monthForm = undefined"
                >
                  {{ month.title }}
                  <span class="planning-meta">
                    <time :datetime="month.month">{{ month.month }}</time>
                    · {{ progress.total ? `${progress.completed}/${progress.total} 项行动` : '无行动' }}
                  </span>
                </RouterLink>
              </li>
            </ul>

            <div v-if="monthForm === 'new' || (monthForm === 'edit' && selectedMonth)" class="planning-month">
              <h4>{{ monthForm === 'edit' ? '编辑月目标' : '新建月目标' }}</h4>
              <MonthGoalForm
                :key="monthForm === 'edit' ? selectedMonth?.id : 'new'"
                :annual-goal-id="selectedGoal.id"
                :annual-goals="data.annualGoals"
                :year="data.year"
                :default-month="data.today.slice(5, 7)"
                :month-goal="monthForm === 'edit' ? selectedMonth : undefined"
                @saved="monthSaved"
                @cancelled="monthForm = undefined"
              />
            </div>

            <article v-else-if="selectedMonth && selectedMonthCard" class="planning-month" aria-label="月计划详情">
              <div class="planning-header">
                <h4 ref="selected-month" tabindex="-1">{{ selectedMonth.title }}</h4>
                <div class="planning-actions">
                  <button type="button" class="secondary-button" @click="monthForm = 'edit'">编辑月目标</button>
                  <DeleteRecordButton :key="selectedMonth.id" resource="month-goals" :id="selectedMonth.id" label="删除月目标"
                    :name="selectedMonth.title" details="每日事项和练习会保留，并解除与此月目标的关联。" @deleted="planDeleted('month')" />
                </div>
              </div>
              <dl v-if="selectedMonth.expected || selectedMonth.review" class="planning-facts">
                <template v-if="selectedMonth.expected"><dt>预期成果</dt><dd>{{ selectedMonth.expected }}</dd></template>
                <template v-if="selectedMonth.review"><dt>月度回顾</dt><dd>{{ selectedMonth.review }}</dd></template>
              </dl>
              <div class="planning-subsection">
                <h4>每日行动</h4>
                <TaskProgress
                  class="annual-plan-progress" label="月目标行动完成进度" v-bind="selectedMonthCard.progress"
                  unit="项行动" empty="还没有关联行动。"
                />
                <div class="planning-controls">
                  <AddButton label="安排每日行动" text variant="secondary" @click="actionForm = 'new'" />
                  <RouterLink class="link-action" :to="{ name: 'practice', query: { month: selectedMonth.id, year: data.year } }">
                    <AppIcon name="calendar" />安排练习<AppIcon name="chevronRight" />
                  </RouterLink>
                </div>
                <ActionLinkPicker :key="'plan-' + selectedMonth.id"
                  :source="{ kind: 'plan', sourceId: selectedMonth.id }" @updated="loadPlan()" />
                <MonthPracticeLinks :key="selectedMonth.id" :month-goal-id="selectedMonth.id" @changed="practiceLinkChanged" />
                <PlanActionForm
                  v-if="actionForm === 'new'"
                  :month-goal-id="selectedMonth.id"
                  :default-date="defaultActionDate"
                  @saved="actionSaved"
                  @cancelled="actionForm = undefined"
                />
                <ul v-if="monthActions.length" class="planning-action-list">
                  <li
                    v-for="action in monthActions"
                    :id="`annual-action-${action.id}`"
                    :key="action.id"
                    class="hover-row"
                    :aria-current="action.id === selectedAction?.id ? 'true' : undefined"
                  >
                    <div class="planning-header">
                      <div>
                        <p class="action-title">{{ action.title }}</p>
                        <p class="planning-meta">
                          <time :datetime="action.date">{{ action.date }}</time> · {{ action.completed ? '已完成' : '待完成' }}
                          <template v-if="action.kind === 'practice' && action.result"> · {{ action.result.minutes }} 分钟</template>
                        </p>
                      </div>
                      <RowActions v-if="actionForm !== action.id" label="行动操作">
                        <RouterLink v-if="action.kind === 'practice'" class="link-action" :to="actionDetailLink(action)!">
                          查看练习<AppIcon name="chevronRight" />
                        </RouterLink>
                        <button
                          v-else class="icon-button" type="button" aria-label="更正行动" data-tooltip="更正行动"
                          @click="actionForm = action.id"
                        ><AppIcon name="edit" /></button>
                        <template v-if="action.kind === 'plan'">
                          <button
                            class="icon-button" type="button" aria-label="解除事项关联" data-tooltip="解除事项关联"
                            :disabled="unlinking" @click="unlinkAction(action)"
                          ><AppIcon name="linkOff" /></button>
                          <DeleteRecordButton
                            resource="actions" :id="action.id" label="删除行动" :name="action.title"
                            details="此事项也会从首页对应日期移除。" :disabled="unlinking" @deleted="actionDeleted(action.id)"
                          />
                        </template>
                      </RowActions>
                    </div>
                    <p v-if="actionError?.id === action.id" class="error-message" role="alert">{{ actionError.message }}</p>
                    <PlanActionForm
                      v-if="actionForm === action.id"
                      :key="action.id"
                      :month-goal-id="selectedMonth.id"
                      :default-date="defaultActionDate"
                      :action="action"
                      @saved="actionSaved"
                      @cancelled="actionForm = undefined"
                    />
                  </li>
                </ul>
              </div>
            </article>
          </section>
        </template>
      </section>
    </div>
  </div>
</template>

<style scoped>
.annual-plan-progress {
  max-width: 320px;
  margin-top: 12px;
}

/* One column on narrow containers; from 760px the goal list sits beside the selected goal. */
.annual-plan {
  container-type: inline-size;
}

.annual-goal-menu a {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--space-1);
  justify-content: stretch;
}

.annual-detail {
  scroll-margin-top: calc(var(--app-header-height) + var(--space-4));
}

.annual-goal-title {
  line-height: 1.4;
}

.annual-goal-bar {
  display: block;
  height: 4px;
  overflow: hidden;
  border-radius: 2px;
  background: var(--line);
}

.annual-goal-bar > span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--accent-ink);
}

@container (min-width: 760px) {
  .annual-layout.has-detail {
    grid-template-columns: minmax(240px, 300px) minmax(0, 1fr);
    align-items: start;
  }

  .annual-layout.has-detail > .annual-list {
    position: sticky;
    top: calc(var(--app-header-height) + var(--space-6));
    max-height: calc(100dvh - var(--app-header-height) - var(--space-12));
    overflow-y: auto;
    overscroll-behavior: contain;
  }

  .annual-layout.has-detail .planning-year {
    flex-wrap: nowrap;
    gap: var(--space-2);
  }

  .annual-layout.has-detail .planning-year input {
    flex: 1 1 88px;
    width: auto;
    min-width: 0;
    padding-inline: var(--space-2);
  }
}
</style>

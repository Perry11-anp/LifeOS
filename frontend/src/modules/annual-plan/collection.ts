import { ref } from 'vue'
import type { Action } from '../../api'
import { request } from '../../api'
import { defineCollection, recordRoute, useCollection } from '../../collection/collection'
import type { Collection, CollectionStore, Progress } from '../../collection/collection'
import { readMoments, setMomentGoal } from '../../library'
import type { Moment } from '../../library'
import { readPlanning, saveRecord } from '../../planning'
import type { AnnualGoal, MonthGoal, PlanningData } from '../../planning'
import { router } from '../../router'
import GoalOutcome from './GoalOutcome.vue'
import MonthActions from './MonthActions.vue'

// One year's plan, the address's `?year=` or the current one. Its goals, month goals and their actions load together
// with the moments goals can link to, shared by both databases.
export const plan = ref<PlanningData>()
const moments = ref<Moment[]>([])
let pending: { year?: number; data: Promise<PlanningData> } | undefined

function planYear() {
  const year = Number(router.currentRoute.value.query.year)
  return Number.isInteger(year) && year >= 1 && year <= 9999 ? year : undefined
}

export async function readPlan() {
  const year = planYear()
  if (!pending || pending.year !== year) {
    const data = Promise.all([readPlanning(year), readMoments()]).then(([planning, linkable]) => {
      moments.value = linkable.moments
      return planning
    })
    pending = { year, data }
    data.finally(() => { if (pending?.data === data) pending = undefined }).catch(() => {})
  }
  plan.value = await pending.data
  return plan.value
}

export function actionsOf(monthId: number) {
  return (plan.value?.actions ?? []).filter((action) => action.monthGoalId === monthId && action.scheduled !== false)
    .sort((a, b) => a.date.localeCompare(b.date) || a.id - b.id)
}

const done = (actions: Action[]): Progress => ({
  completed: actions.filter((action) => action.completed).length, total: actions.length, unit: '项行动',
})
const yearQuery = () => ({ year: String(plan.value?.year) })

// A goal with a target counts toward it; one without is simply done or not.
const outcome = (goal: AnnualGoal): Progress => goal.target === null
  ? { completed: Number(goal.completed), total: 1, unit: '', text: goal.completed ? '已完成' : '进行中' }
  : { completed: goal.achieved ?? 0, total: goal.target, unit: goal.unit ?? '', text: `${goal.achieved ?? 0}/${goal.target} ${goal.unit}` }

export const annualGoals: Collection<AnnualGoal> = defineCollection<AnnualGoal>({
  name: 'annual-goals',
  module: 'annual-plan',
  label: '年度目标',
  noun: '年度目标',
  fields: [
    { key: 'title', label: '名称', type: 'text' },
    { key: 'outcome', label: '年度成果', type: 'progress', value: outcome, editor: GoalOutcome },
    {
      key: 'status', label: '状态', type: 'select', value: (goal) => goal.completed ? 'done' : 'active',
      options: [{ value: 'active', label: '进行中', color: 'blue' }, { value: 'done', label: '已完成', color: 'green' }],
    },
    { key: 'priority', label: '优先级', type: 'text' },
    {
      key: 'dreamId', label: '关联理想', type: 'relation',
      choices: () => plan.value?.dreams.map((dream) => ({
        value: dream.id, label: dream.title, to: { name: 'dreams', params: { id: dream.id } },
      })) ?? [],
    },
    {
      key: 'actions', label: '关联行动', type: 'progress',
      value: (goal) => done(months.rows.value.filter((month) => month.annualGoalId === goal.id).flatMap((month) => actionsOf(month.id))),
    },
    {
      key: 'months', label: '月目标', type: 'links',
      value: (goal) => months.rows.value.filter((month) => month.annualGoalId === goal.id).map((month) => ({
        value: month.id, label: month.title, to: recordRoute(monthGoals, month.id, yearQuery()),
      })),
      add: (goal) => ({ label: '新建月目标', to: recordRoute(monthGoals, 'new', { ...yearQuery(), goal: String(goal.id) }) }),
    },
    { key: 'criteria', label: '达成标准', type: 'longText' },
    { key: 'progress', label: '阶段成果', type: 'longText' },
    {
      key: 'moments', label: '重要时刻', type: 'links',
      value: (goal) => moments.value.filter((moment) => moment.goalId === goal.id).map((moment) => ({
        value: moment.id, label: moment.title, detail: `${moment.year} 年`,
        to: { name: 'moments', query: { year: moment.year, moment: moment.id } },
      })),
      choices: (goal) => moments.value.filter((moment) => moment.goalId !== goal.id).map((moment) => {
        const owner = plan.value?.annualChoices.find((item) => item.id === moment.goalId)
        return { value: moment.id, label: `${moment.year} 年 · ${moment.title}${owner ? `（当前目标：${owner.title}）` : ''}` }
      }),
      async link(id, goal) {
        const saved = await setMomentGoal(Number(id), goal?.id ?? null)
        moments.value.find((moment) => moment.id === saved.id)!.goalId = saved.goalId
      },
      add: (goal) => ({ label: '记录为重要时刻', to: { name: 'moments', query: { goal: goal.id } } }),
    },
  ],
  views: ['gallery', 'table', 'board', 'list'],
  defaultView: {
    type: 'gallery', sort: null, hidden: ['status', 'priority', 'actions', 'months', 'criteria', 'progress', 'moments'],
  },
  group: 'status',
  deleteDetails: '下属月目标会一并删除。每日事项、练习和重要时刻会保留，并解除相关关联。',
  async load() {
    return (await readPlan()).annualGoals
  },
  create: async (title) => saveRecord<AnnualGoal>('/api/annual-goals', {
    title, year: (plan.value ?? await readPlan()).year, dreamId: Number(router.currentRoute.value.query.dream) || null,
  }),
  update: (id, change) => saveRecord<AnnualGoal>('/api/annual-goals', change, id),
  async remove(id) {
    await request(`/api/annual-goals/${id}`, '删除失败，请重试。', { method: 'DELETE' }, true)
    await months.load()
  },
})

export const monthGoals: Collection<MonthGoal> = defineCollection<MonthGoal>({
  name: 'month-goals',
  module: 'annual-plan',
  path: 'month-goals',
  label: '月目标',
  noun: '月目标',
  fields: [
    { key: 'title', label: '名称', type: 'text' },
    {
      key: 'month', label: '月份', type: 'select',
      choices: (month) => Array.from({ length: 12 }, (_, index) => ({
        value: `${month.month.slice(0, 4)}-${String(index + 1).padStart(2, '0')}`, label: `${index + 1} 月`,
      })),
    },
    {
      key: 'annualGoalId', label: '年度目标', type: 'select',
      choices: () => goals.rows.value.map((goal) => ({
        value: goal.id, label: goal.title, to: recordRoute(annualGoals, goal.id, yearQuery()),
      })),
    },
    { key: 'actions', label: '每日行动', type: 'progress', value: (month) => done(actionsOf(month.id)), editor: MonthActions },
    { key: 'expected', label: '预期成果', type: 'longText' },
    { key: 'review', label: '月度回顾', type: 'longText' },
  ],
  views: ['board', 'table', 'list', 'gallery'],
  defaultView: { type: 'board', sort: null, hidden: ['expected', 'review'] },
  group: 'month',
  deleteDetails: '每日事项和练习会保留，并解除与此月目标的关联。',
  async load() {
    return (await readPlan()).monthGoals
  },
  // A new month goal belongs to the goal it was added from, or the year's first, in this month when it is that year.
  create(title) {
    const { year, today } = plan.value!
    const goal = Number(router.currentRoute.value.query.goal) || goals.rows.value[0]?.id
    if (!goal) return Promise.reject(new Error('请先新建年度目标。'))
    const month = today.startsWith(`${String(year).padStart(4, '0')}-`) ? today.slice(0, 7) : `${String(year).padStart(4, '0')}-01`
    return saveRecord<MonthGoal>('/api/month-goals', { title, annualGoalId: goal, month })
  },
  update: (id, change) => saveRecord<MonthGoal>('/api/month-goals', change, id),
  async remove(id) {
    await request(`/api/month-goals/${id}`, '删除失败，请重试。', { method: 'DELETE' }, true)
    if (plan.value) plan.value.actions = plan.value.actions.filter((action) => action.monthGoalId !== id)
  },
})

const goals: CollectionStore<AnnualGoal> = useCollection(annualGoals)
const months: CollectionStore<MonthGoal> = useCollection(monthGoals)

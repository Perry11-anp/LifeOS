import type { RouteLocationRaw } from 'vue-router'
import { request } from './api'
import type { Action, PracticeResult } from './api'

export type { PracticeResult } from './api'

export interface Dream {
  id: number
  title: string
  reason: string
  criteria: string
  targetDate: string | null
}

export interface AnnualGoal {
  id: number
  year: number
  dreamId: number | null
  priority: string
  title: string
  criteria: string
  unit: string | null
  target: number | null
  achieved: number | null
  progress: string
  completed: boolean
}

export interface MonthGoal {
  id: number
  annualGoalId: number
  month: string
  title: string
  expected: string
  review: string
}

export interface PlanningData {
  year: number
  today: string
  years: number[]
  dreams: Dream[]
  annualGoals: AnnualGoal[]
  monthGoals: MonthGoal[]
  actions: Action[]
  annualChoices: Array<Pick<AnnualGoal, 'id' | 'year' | 'title' | 'dreamId' | 'completed'>>
  dreamLinks: Array<Pick<AnnualGoal, 'id' | 'year' | 'title'> & { dreamId: number }>
}

interface PlanProgress {
  completed: number
  total: number
}

interface MonthPlanCard {
  month: MonthGoal
  actions: Action[]
  progress: PlanProgress
}

export interface AnnualPlanCard {
  goal: AnnualGoal
  months: MonthPlanCard[]
  progress: PlanProgress
}

export function annualPlanCards(data: PlanningData): AnnualPlanCard[] {
  const actionsByMonth = new Map<number, Action[]>()
  for (const action of data.actions) {
    if (action.monthGoalId == null || action.scheduled === false) continue
    const actions = actionsByMonth.get(action.monthGoalId) ?? []
    actions.push(action)
    actionsByMonth.set(action.monthGoalId, actions)
  }

  const monthsByGoal = new Map<number, MonthPlanCard[]>()
  for (const month of data.monthGoals) {
    const actions = actionsByMonth.get(month.id) ?? []
    actions.sort((a, b) => a.date.localeCompare(b.date) || a.id - b.id)
    const months = monthsByGoal.get(month.annualGoalId) ?? []
    months.push({ month, actions, progress: { completed: actions.filter((action) => action.completed).length, total: actions.length } })
    monthsByGoal.set(month.annualGoalId, months)
  }

  return data.annualGoals.map((goal) => {
    const months = monthsByGoal.get(goal.id) ?? []
    months.sort((a, b) => a.month.month.localeCompare(b.month.month) || a.month.id - b.month.id)
    const progress = months.reduce((count, { progress }) => ({
      completed: count.completed + progress.completed,
      total: count.total + progress.total,
    }), { completed: 0, total: 0 })
    return { goal, months, progress }
  })
}

export interface Skill {
  id: number
  name: string
}

export interface PracticeData {
  today: string
  skills: Skill[]
  actions: Action[]
}

export interface PlannedActionInput {
  kind: 'plan' | 'practice'
  title: string
  date: string
  monthGoalId?: number | null
  skillId?: number
  difficulty?: string
  method?: string
  result?: PracticeResult
}

export type PlannedActionUpdate = Partial<Omit<PlannedActionInput, 'kind'>> & { completed?: boolean }

export function saveRecord<T>(path: string, draft: object, id?: number) {
  return request<T>(id === undefined ? path : `${path}/${id}`, '保存失败，请重试。', {
    method: id === undefined ? 'POST' : 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(draft),
  }, true)
}

export function readPlanning(year?: number) {
  const query = year === undefined ? '' : `?year=${year}`
  return request<PlanningData>(`/api/planning${query}`, '目标计划加载失败，请重试。')
}

export function readPractice() {
  return request<PracticeData>('/api/practice', '练习记录加载失败，请重试。')
}

export function saveDream(draft: Omit<Dream, 'id'>, id?: number) {
  return saveRecord<Dream>('/api/dreams', draft, id)
}

export function saveAnnualGoal(draft: Omit<AnnualGoal, 'id'>, id?: number) {
  return saveRecord<AnnualGoal>('/api/annual-goals', draft, id)
}

export function linkAnnualGoal(id: number, dreamId: number | null) {
  return saveRecord<AnnualGoal>('/api/annual-goals', { dreamId }, id)
}

export function saveMonthGoal(draft: Omit<MonthGoal, 'id'>, id?: number) {
  return saveRecord<MonthGoal>('/api/month-goals', draft, id)
}

export function saveSkill(draft: Omit<Skill, 'id'>, id?: number) {
  return saveRecord<Skill>('/api/skills', draft, id)
}

export function createPlannedAction(draft: PlannedActionInput) {
  return saveRecord<Action>('/api/actions', draft)
}

export function patchPlannedAction(id: number, draft: PlannedActionUpdate) {
  return saveRecord<Action>('/api/actions', draft, id)
}

export function monthGoalLink(monthGoalId: number, annualYear?: number | null) {
  return { name: 'annual-plan', params: { collection: 'month-goals', id: monthGoalId }, query: { year: annualYear } }
}

export function actionDetailLink(action: Action): RouteLocationRaw | undefined {
  if (action.kind === 'practice') return { name: 'practice', query: { action: action.id } }
  if (action.kind === 'project') return { name: 'career', params: { id: action.projectId } }
  if (action.kind === 'contact') {
    return { name: 'career', params: { collection: 'career-contacts', id: action.contactId }, query: { action: action.id } }
  }
  if (action.kind === 'learning') return { name: 'learning', query: { resource: action.resourceId } }
  if (action.kind === 'hobby') return { name: 'hobbies', query: { hobby: action.hobbyId } }
  if (action.monthGoalId) return monthGoalLink(action.monthGoalId, action.annualYear)
}

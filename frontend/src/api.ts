import type { HealthActivity } from './health'
import { lifeosFetch } from './transport'

export interface PracticeResult {
  minutes: number
  feedback: string
  nextStep: string
  practicedOn: string
}

export interface Action {
  id: number
  title: string
  date: string
  completed: boolean
  kind?: 'temporary' | 'plan' | 'practice' | 'project' | 'contact' | 'learning' | 'hobby'
  monthGoalId?: number | null
  annualYear?: number | null
  skillId?: number
  difficulty?: string
  method?: string
  result?: PracticeResult | null
  scheduled?: boolean
  projectId?: number
  contactId?: number
  resourceId?: number
  hobbyId?: number
}

export interface DailyActions {
  date: string
  actions: Action[]
  wealthReview?: { month: string; completed: boolean }
  healthActivities?: HealthActivity[]
}

export const actionSourceLabels = {
  plan: '年度计划 · 月目标',
  project: '事业发展 · 项目',
  contact: '事业发展 · 人脉',
  learning: '终身学习 · 学习资料',
  hobby: '兴趣爱好',
}

export type ActionSourceKind = keyof typeof actionSourceLabels
export type ActionLink = { kind: ActionSourceKind; sourceId: number } | { kind: 'temporary' }

interface ActionLinkOptions {
  actions: Array<Pick<Action, 'id' | 'title' | 'date' | 'completed'>>
  skills: Array<{ id: number; name: string }>
  sources: Record<ActionSourceKind, Array<{ id: number; label: string; actionId?: number | null }>>
}

export function actionLinkOptions() {
  return request<ActionLinkOptions>('/api/action-links', '关联选项加载失败，请重试。')
}

export function currentActionLink(action: Action): ActionLink | undefined {
  switch (action.kind) {
    case 'plan': return action.monthGoalId ? { kind: 'plan', sourceId: action.monthGoalId } : undefined
    case 'project': return action.projectId ? { kind: 'project', sourceId: action.projectId } : undefined
    case 'contact': return action.contactId ? { kind: 'contact', sourceId: action.contactId } : undefined
    case 'learning': return action.resourceId ? { kind: 'learning', sourceId: action.resourceId } : undefined
    case 'hobby': return action.hobbyId ? { kind: 'hobby', sourceId: action.hobbyId } : undefined
    case 'practice': return undefined
    default: return { kind: 'temporary' }
  }
}

export function saveActionLink(id: number, link: ActionLink, expected?: ActionLink) {
  return request<Action>(`/api/action-links/${id}`, '保存关联失败，请重试。', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...link, expected }),
  }, true)
}

type ActionUpdate = Partial<Pick<Action, 'title' | 'completed' | 'date' | 'result'>>

export async function request<T>(
  path: string,
  fallbackError: string,
  init?: RequestInit,
  showServerError = false,
): Promise<T> {
  let message = fallbackError
  try {
    const response = await lifeosFetch(path, init)
    if (response.ok) return (await response.json()) as T
    if (showServerError) {
      const body = await response.json() as { error?: unknown }
      if (typeof body.error === 'string' && body.error) message = body.error
    }
  } catch {
    // Network failures and non-JSON error responses use the same retry message.
  }
  throw new Error(message)
}

function writeAction(path: string, method: 'POST' | 'PATCH', update: ActionUpdate) {
  return request<Action>(path, '保存失败，请重试。', {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(update),
  })
}

export function readTodayActions(date?: string) {
  const query = date ? `?date=${encodeURIComponent(date)}` : ''
  return request<DailyActions>(`/api/actions${query}`, '计划加载失败，请重试。')
}

export function addAction(title: string) {
  return writeAction('/api/actions', 'POST', { title })
}

export function updateAction(id: number, update: ActionUpdate) {
  return writeAction(`/api/actions/${id}`, 'PATCH', update)
}

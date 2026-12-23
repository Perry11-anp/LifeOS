import type { HealthActivity } from './health'
import { serverMessage, t } from './i18n'
import { formatMonth, knowToday } from './i18n/format'
import type { MessageKey } from './i18n'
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

export const actionSourceKinds = ['plan', 'project', 'contact', 'learning', 'hobby'] as const
export type ActionSourceKind = typeof actionSourceKinds[number]
export type ActionLink = { kind: ActionSourceKind; sourceId: number } | { kind: 'temporary' }

interface ActionLinkOptions {
  actions: Array<Pick<Action, 'id' | 'title' | 'date' | 'completed'>>
  skills: Array<{ id: number; name: string }>
  sources: Record<ActionSourceKind, Array<{ id: number; label: string; actionId?: number | null }>>
}

export async function actionLinkOptions() {
  const options = await request<ActionLinkOptions>('/api/action-links', 'failed.load')
  // The server puts the month before the name of a month goal, as 2026-11.
  for (const option of options.sources.plan) option.label = option.label.replace(/^\d{4}-\d{2}/, (month) => formatMonth(month))
  return options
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
  return request<Action>(`/api/action-links/${id}`, 'failed.save', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...link, expected }),
  }, true)
}

type ActionUpdate = Partial<Pick<Action, 'title' | 'completed' | 'date' | 'result'>>

/** A read whose `last` is the response this tab received earlier from the same address, if any. */
export type Read<T> = Promise<T> & { last?: T }

// The latest response from each address read in this tab: a page opened again shows it while it reads again.
const lastResponses = new Map<string, unknown>()
const pendingWrites = new Set<Promise<unknown>>()
let startedWrites = 0

/** Forgets the responses this tab kept, after the data or the home page settings have changed wholesale. */
export function forgetResponses() {
  lastResponses.clear()
}

export function request<T>(
  path: string,
  failure: MessageKey,
  init?: RequestInit,
  showServerError = false,
): Read<T> {
  if (init?.method && init.method !== 'GET') {
    startedWrites++
    const write = send<T>(path, failure, init, showServerError)
    pendingWrites.add(write)
    void write.finally(() => pendingWrites.delete(write)).catch(() => undefined)
    return write
  }
  const read: Read<T> = readLatest<T>(path, failure, init, showServerError)
  read.last = lastResponses.get(path) as T | undefined
  return read
}

// A read that overlapped a save may have been answered before it, so it waits for the saves and reads again.
// Otherwise a page showing earlier data could lose an edit made while it was reading.
async function readLatest<T>(path: string, failure: MessageKey, init?: RequestInit, showServerError = false) {
  for (let attempt = 1; ; attempt++) {
    const quiet = pendingWrites.size === 0
    const writes = startedWrites
    const data = await send<T>(path, failure, init, showServerError)
    if ((quiet && writes === startedWrites) || attempt === 3) {
      // An unchanged response keeps the earlier object, so a page already showing it neither renders nor scrolls again.
      const last = lastResponses.get(path)
      const latest = last !== undefined && JSON.stringify(last) === JSON.stringify(data) ? last as T : data
      lastResponses.set(path, latest)
      return latest
    }
    await Promise.allSettled(pendingWrites)
  }
}

async function send<T>(path: string, failure: MessageKey, init?: RequestInit, showServerError = false): Promise<T> {
  let message = t(failure)
  try {
    const response = await lifeosFetch(path, init)
    if (response.ok) {
      const data = await response.json() as T & { today?: string }
      if (data?.today) knowToday(data.today)
      return data
    }
    if (showServerError) {
      const body = await response.json() as { error?: unknown }
      if (typeof body.error === 'string' && body.error) message = serverMessage(body.error, message)
    }
  } catch {
    // Network failures and non-JSON error responses use the same retry message.
  }
  throw new Error(message)
}

// The home page shows a new or ticked action before its save answers, so the save goes on if the page is closed.
function writeAction(path: string, method: 'POST' | 'PATCH', update: ActionUpdate) {
  return request<Action>(path, 'failed.save', {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(update),
    keepalive: true,
  })
}

export function readTodayActions(date?: string) {
  const query = date ? `?date=${encodeURIComponent(date)}` : ''
  return request<DailyActions>(`/api/actions${query}`, 'failed.load')
}

export function addAction(title: string) {
  return writeAction('/api/actions', 'POST', { title })
}

export function updateAction(id: number, update: ActionUpdate) {
  return writeAction(`/api/actions/${id}`, 'PATCH', update)
}

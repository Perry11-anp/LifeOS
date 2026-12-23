import type { HealthActivity } from './health'
import { serverMessage, t } from './i18n'
import { formatMonth, knowToday } from './i18n/format'
import type { MessageKey } from './i18n'
import { afterCreating, createAs, withRealIds } from './new-records'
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
  today: string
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

/** The action as it is once it belongs to something else. */
export function relinked(action: Action, link: ActionLink): Action {
  const source = (kind: ActionSourceKind) => link.kind === kind ? link.sourceId : undefined
  return {
    ...action, kind: link.kind, monthGoalId: source('plan') ?? null, annualYear: null,
    projectId: source('project'), contactId: source('contact'), resourceId: source('learning'), hobbyId: source('hobby'),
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

/** A read whose `last` is the response this tab received earlier from the same address, if any. `keep` puts another in its place. */
export type Read<T> = Promise<T> & { last?: T; keep?: (shown: T) => void }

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
    const write = sendWrite<T>(path, failure, init, showServerError)
    pendingWrites.add(write)
    void write.finally(() => pendingWrites.delete(write)).catch(() => undefined)
    return write
  }
  return Object.assign(readLatest<T>(path, failure, init, showServerError), {
    last: lastResponses.get(path) as T | undefined, keep: (shown: T) => { lastResponses.set(path, shown) },
  })
}

// Pages show a change before its save is back. The save goes on when the page is closed; browsers allow that up to 64 KB,
// so an image has to be waited for. Changes of one record are sent one after another, so the last one made wins.
const latestWrites = new Map<string, Promise<unknown>>()
const keptAlive = 5_000

// Until a write that waits for another one is sent, the browser asks before the page closes.
let unsent = 0
window.addEventListener('beforeunload', (event) => { if (unsent) event.preventDefault() })

async function waitFor(before: Promise<unknown>) {
  unsent++
  try {
    await before
  } finally {
    unsent--
  }
}

async function sendWrite<T>(path: string, failure: MessageKey, init: RequestInit, showServerError: boolean): Promise<T> {
  const { body } = init
  const text = typeof body === 'string' ? body : ''
  const creating = afterCreating(path + text)
  if (creating) {
    await waitFor(creating)
    path = withRealIds(path)
    init = { ...init, body: withRealIds(text) }
  }
  const keepalive = !body || (text !== '' && text.length < keptAlive)
  const write = () => send<T>(path, failure, { ...init, keepalive }, showServerError)
  if (init.method === 'POST') return write()

  const before = latestWrites.get(path)
  const latest = before ? waitFor(before.catch(() => undefined)).then(write) : write()
  latestWrites.set(path, latest)
  try {
    return await latest
  } finally {
    if (latestWrites.get(path) === latest) latestWrites.delete(path)
  }
}

// A read that overlapped a save may have been answered before it, so it waits for the saves and reads again.
// Otherwise a page showing earlier data could lose an edit made while it was reading.
async function readLatest<T>(path: string, failure: MessageKey, init?: RequestInit, showServerError = false) {
  for (let attempt = 1; ; attempt++) {
    while (pendingWrites.size) await Promise.allSettled(pendingWrites)
    const writes = startedWrites
    const data = await send<T>(path, failure, init, showServerError)
    if (writes === startedWrites || attempt === 3) {
      // An unchanged response keeps the earlier object, so a page already showing it neither renders nor scrolls again.
      const last = lastResponses.get(path)
      const latest = last !== undefined && JSON.stringify(last) === JSON.stringify(data) ? last as T : data
      lastResponses.set(path, latest)
      return latest
    }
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

function writeAction(path: string, method: 'POST' | 'PATCH', update: ActionUpdate) {
  return request<Action>(path, 'failed.save', {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(update),
  })
}

export function readTodayActions(date?: string) {
  const query = date ? `?date=${encodeURIComponent(date)}` : ''
  return request<DailyActions>(`/api/actions${query}`, 'failed.load')
}

export function addAction(id: number, title: string) {
  return createAs('actions', id, writeAction('/api/actions', 'POST', { title }))
}

export function updateAction(id: number, update: ActionUpdate) {
  return writeAction(`/api/actions/${id}`, 'PATCH', update)
}

export interface Action {
  id: number
  title: string
  date: string
  completed: boolean
}

export interface DailyActions {
  date: string
  actions: Action[]
}

type ActionUpdate = Partial<Pick<Action, 'title' | 'completed'>>

async function request<T>(
  path: string,
  fallbackError: string,
  init?: RequestInit,
): Promise<T> {
  try {
    const response = await fetch(path, init)
    if (response.ok) return (await response.json()) as T
  } catch {
    // Network failures and non-JSON error responses use the same retry message.
  }
  throw new Error(fallbackError)
}

function writeAction(path: string, method: 'POST' | 'PATCH', update: ActionUpdate) {
  return request<Action>(path, '保存失败，请重试。', {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(update),
  })
}

export function readTodayActions() {
  return request<DailyActions>('/api/actions', '今日计划加载失败，请重试。')
}

export function addAction(title: string) {
  return writeAction('/api/actions', 'POST', { title })
}

export function updateAction(id: number, update: ActionUpdate) {
  return writeAction(`/api/actions/${id}`, 'PATCH', update)
}

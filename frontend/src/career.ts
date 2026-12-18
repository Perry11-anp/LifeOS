import { request } from './api'
import type { Action } from './api'

export interface Project {
  id: number
  name: string
  status: 'planned' | 'active' | 'completed'
  delivery: string
  deadline: string | null
  nextStep: string
  actionDate: string | null
  actionId: number | null
  actionCompleted: boolean
}

export interface Contact {
  id: number
  name: string
  background: string
  frequency: number | null
  nextDate: string | null
  actionId: number | null
}

export interface Communication {
  id: number
  contactId: number
  date: string
  notes: string
  actionId: number | null
}

export interface ProjectTodo {
  id: number
  projectId: number
  title: string
  completed: boolean
}

type CareerAction = Pick<Action, 'id' | 'title' | 'date' | 'completed'>

interface CareerData {
  today: string
  projects: Project[]
  todos: ProjectTodo[]
  actions: Array<CareerAction & ({ kind: 'project'; projectId: number } | { kind: 'contact'; contactId: number })>
  contacts: Contact[]
  communications: Communication[]
}

export function readCareer() {
  return request<CareerData>('/api/career', '事业记录加载失败，请重试。')
}

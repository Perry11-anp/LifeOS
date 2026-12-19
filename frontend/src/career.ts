import { request } from './api'
import type { Action } from './api'
import { saveRecord } from './planning'

export const projectStages = [
  { id: 'planned', label: '待开始' },
  { id: 'active', label: '进行中' },
  { id: 'completed', label: '已完成' },
] as const

export interface Project {
  id: number
  name: string
  status: typeof projectStages[number]['id']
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

export type ProjectAction = Pick<Action, 'id' | 'title' | 'date' | 'completed'> & { kind: 'project'; projectId: number }
type ContactAction = Pick<Action, 'id' | 'title' | 'date' | 'completed'> & { kind: 'contact'; contactId: number }

export function createProjectTodo(projectId: number, title: string) {
  return saveRecord<ProjectTodo>('/api/career-todos', { projectId, title })
}

export function setProjectTodoCompleted(id: number, completed: boolean) {
  return saveRecord<ProjectTodo>('/api/career-todos', { completed }, id)
}

export function updateProjectTodo(id: number, changes: Partial<Pick<ProjectTodo, 'projectId' | 'title'>>) {
  return saveRecord<ProjectTodo>('/api/career-todos', changes, id)
}

interface CareerData {
  today: string
  projects: Project[]
  todos: ProjectTodo[]
  actions: Array<ProjectAction | ContactAction>
  contacts: Contact[]
  communications: Communication[]
}

export function readCareer() {
  return request<CareerData>('/api/career', '事业记录加载失败，请重试。')
}

export function saveProject(draft: Partial<Omit<Project, 'id' | 'actionId' | 'actionCompleted'>>, id?: number) {
  return saveRecord<Project>('/api/career-projects', draft, id)
}

export function saveContact(draft: Omit<Contact, 'id' | 'actionId'>, id?: number) {
  return saveRecord<Contact>('/api/career-contacts', draft, id)
}

type CommunicationInput = Pick<Communication, 'date' | 'notes'>

export function saveCommunication(
  draft: CommunicationInput & { contactId?: number; actionId?: number; nextDate?: string },
  id?: number,
) {
  return saveRecord<Communication>('/api/career-communications', draft, id)
}

export function moveCommunication(id: number, contactId: number) {
  return saveRecord<Communication>('/api/career-communications', { contactId }, id)
}

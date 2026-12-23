import { request } from './api'
import type { Action } from './api'
import { locale } from './i18n'
import { saveRecord } from './planning'

export const projectStages = ['planned', 'active', 'completed'] as const
export type ProjectStage = typeof projectStages[number]

export interface Project {
  id: number
  name: string
  status: ProjectStage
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
export type ContactAction = Pick<Action, 'id' | 'title' | 'date' | 'completed'> & { kind: 'contact'; contactId: number }

export function createProjectTodo(projectId: number, title: string) {
  return saveRecord<ProjectTodo>('/api/career-todos', { projectId, title })
}

export function setProjectTodoCompleted(id: number, completed: boolean) {
  return saveRecord<ProjectTodo>('/api/career-todos', { completed }, id)
}

export function updateProjectTodo(id: number, changes: Partial<Pick<ProjectTodo, 'projectId' | 'title'>>) {
  return saveRecord<ProjectTodo>('/api/career-todos', changes, id)
}

export interface CareerData {
  today: string
  projects: Project[]
  todos: ProjectTodo[]
  actions: Array<ProjectAction | ContactAction>
  contacts: Contact[]
  communications: Communication[]
}

export function readCareer() {
  return request<CareerData>('/api/career', 'failed.load')
}

export function saveProject(draft: Partial<Omit<Project, 'id' | 'actionId' | 'actionCompleted'>>, id?: number) {
  return saveRecord<Project>('/api/career-projects', draft, id)
}

// `language`: the server names the to-do for getting in touch.
export function saveContact(draft: Partial<Omit<Contact, 'id' | 'actionId'>>, id?: number) {
  return saveRecord<Contact>('/api/career-contacts', { ...draft, language: locale.value }, id)
}

type CommunicationInput = Pick<Communication, 'date' | 'notes'>

export function saveCommunication(
  draft: CommunicationInput & { contactId?: number; actionId?: number; nextDate?: string },
  id?: number,
) {
  return saveRecord<Communication>('/api/career-communications', id ? draft : { ...draft, language: locale.value }, id)
}

export function moveCommunication(id: number, contactId: number) {
  return saveRecord<Communication>('/api/career-communications', { contactId }, id)
}

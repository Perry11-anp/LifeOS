import { request } from './api'
import type { Action } from './api'
import { drop, put } from './composables/records'
import { locale, t } from './i18n'
import { createAs, isNew, sameRecord } from './new-records'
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

export function saveProjectTodo(changes: Partial<Omit<ProjectTodo, 'id'>>, id: number) {
  return saveRecord<ProjectTodo>('career-todos', changes, id)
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

/**
 * The data with the step of each project and the follow-up of each contact read from their to-dos, as the server does it:
 * a page that shows a change of a to-do before it is saved needs no edit for these.
 */
export function followActions(data: CareerData): CareerData {
  const { actions } = data
  return {
    ...data,
    projects: data.projects.map((project) => {
      const steps = actions.filter((action) => action.kind === 'project' && action.projectId === project.id)
      const current = steps.find(({ id }) => id === project.actionId)
      const step = current && !current.completed ? current : steps.filter(({ completed }) => !completed).pop() ?? current
      if (step) return { ...project, actionId: step.id, nextStep: step.title, actionDate: step.date, actionCompleted: step.completed }
      // The name of a step stays without a day when its to-do is deleted, and leaves with it when it is unlinked.
      const unlinked = actions.some(({ id }) => id === project.actionId)
      return { ...project, actionId: null, nextStep: unlinked ? '' : project.nextStep, actionDate: null, actionCompleted: false }
    }),
    contacts: data.contacts.map((contact) => {
      const next = actions.find((action) => action.kind === 'contact' && action.contactId === contact.id && !action.completed)
      return { ...contact, actionId: next?.id ?? null, nextDate: next?.date ?? null }
    }),
  }
}

/** The server plans a to-do along with a record: `id` is the passing one the page shows it by until the answer names it. */
function planning<T>(saving: Promise<T>, id: number | undefined, plannedId: (saved: T) => number | null) {
  if (id) void createAs('actions', id, saving.then((saved) => ({ id: plannedId(saved)! })))
  return saving
}

export function saveProject(draft: Partial<Omit<Project, 'id' | 'actionId' | 'actionCompleted'>>, id: number, stepId?: number) {
  return planning(saveRecord<Project>('career-projects', draft, id), stepId, ({ actionId }) => actionId)
}

// `language`: the server names the to-do for getting in touch.
export function saveContact(draft: Partial<Omit<Contact, 'id' | 'actionId'>>, id: number, followUpId?: number) {
  return planning(saveRecord<Contact>('career-contacts', { ...draft, language: locale.value }, id), followUpId, ({ actionId }) => actionId)
}

export function saveCommunication(
  draft: Partial<Pick<Communication, 'contactId' | 'date' | 'notes'>> & { actionId?: number; nextDate?: string }, id: number, followUpId?: number,
) {
  const saving = saveRecord<Communication & { followUpId?: number }>(
    'career-communications', isNew(id) ? { ...draft, language: locale.value } : draft, id,
  )
  return planning(saving, followUpId, (saved) => saved.followUpId ?? null)
}

/** Shows when a contact is next followed up: the open to-do moves or leaves, and without one there is a new one, by the passing id. */
export function putFollowUp(actions: CareerData['actions'], { id: contactId, name }: Pick<Contact, 'id' | 'name'>, date: string | null, id?: number) {
  const open = actions.find((action) => action.kind === 'contact' && sameRecord(action.contactId, contactId) && !action.completed)
  if (open && date) put(actions, { id: open.id, date })
  else if (open) drop(actions, open.id)
  else if (date && id) put(actions, { id, title: t('career.followUpOf', { name }), date, completed: false, kind: 'contact', contactId })
}

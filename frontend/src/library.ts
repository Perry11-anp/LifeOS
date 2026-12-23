import { request } from './api'
import { t } from './i18n'
import type { Action } from './api'
import { saveRecord } from './planning'

export interface Collection {
  id: number
  name: string
  description: string
}

export const resourceKinds = ['book', 'course', 'other'] as const
export const resourceStates = ['planned', 'active', 'completed'] as const

export interface LearningResource {
  id: number
  name: string
  directionId: number
  kind: typeof resourceKinds[number]
  status: typeof resourceStates[number]
  notes: string
  application: string
}

export interface HobbyEntry {
  id: number
  hobbyId: number
  name: string
  kind: 'activity' | 'work'
  date: string
  notes: string
  location: string
  rating: number | null
  attachmentId: number | null
}

export interface Moment {
  id: number
  title: string
  year: number
  date: string | null
  significance: string
  goalId: number | null
}

interface LearningData {
  today: string
  directions: Collection[]
  resources: LearningResource[]
  actions: Action[]
}

interface HobbyData {
  today: string
  hobbies: Collection[]
  entries: HobbyEntry[]
  actions: Action[]
}

interface MomentsData {
  today: string
  goals: { id: number; title: string; year: number; completed: boolean }[]
  moments: Moment[]
}

export function readLearning() {
  return request<LearningData>('/api/learning', 'failed.load')
}

export function readHobbies() {
  return request<HobbyData>('/api/hobbies', 'failed.load')
}

export function readMoments() {
  return request<MomentsData>('/api/moments', 'failed.load')
}

export function saveCollection(module: 'learning-directions' | 'hobbies', values: Omit<Collection, 'id'>, id?: number) {
  return saveRecord<Collection>(`/api/${module}`, values, id)
}

export function saveResource(values: Omit<LearningResource, 'id'>, id?: number) {
  return saveRecord<LearningResource>('/api/learning-resources', values, id)
}

export function moveLearningResource(id: number, directionId: number) {
  return saveRecord<LearningResource>('/api/learning-resources', { directionId }, id)
}

export function saveHobbyEntry(values: Omit<HobbyEntry, 'id' | 'attachmentId'> & { image?: { name: string; data: string } | null }, id?: number) {
  return saveRecord<HobbyEntry>('/api/hobby-entries', values, id)
}

export function setResourceStatus(id: number, status: LearningResource['status']) {
  return saveRecord<LearningResource>('/api/learning-resources', { status }, id)
}

export function moveHobbyEntry(id: number, hobbyId: number) {
  return saveRecord<HobbyEntry>('/api/hobby-entries', { hobbyId }, id)
}

export function saveMoment(values: Omit<Moment, 'id' | 'goalId'> & { goalId?: number | null }, id?: number) {
  return saveRecord<Moment>('/api/moments', values, id)
}

export function setMomentGoal(id: number, goalId: number | null) {
  return saveRecord<Moment>('/api/moments', { goalId }, id)
}

export function saveLibraryAction(source: { kind: 'learning'; resourceId: number } | { kind: 'hobby'; hobbyId: number }, title: string, date: string) {
  return saveRecord<Action>('/api/actions', { ...source, title, date })
}

export function encodeImage(file: File): Promise<{ name: string; data: string }> {
  if (file.size > 8 * 1024 * 1024) return Promise.reject(new Error(t('failed.imageSize')))
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = () => reject(new Error(t('failed.image')))
    reader.onload = () => resolve({ name: file.name, data: String(reader.result).split(',')[1] ?? '' })
    reader.readAsDataURL(file)
  })
}

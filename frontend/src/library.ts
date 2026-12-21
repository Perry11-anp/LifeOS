import { onMounted, ref, shallowRef } from 'vue'
import { request } from './api'
import type { Action, Read } from './api'
import { saveRecord } from './planning'

export interface Collection {
  id: number
  name: string
  description: string
}

export const resourceKinds = { book: '书籍', course: '课程', other: '其他资料' }
export const resourceStates = { planned: '想学', active: '在学', completed: '已学完' }

export interface LearningResource {
  id: number
  name: string
  directionId: number
  kind: keyof typeof resourceKinds
  status: keyof typeof resourceStates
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
  return request<LearningData>('/api/learning', '学习资料加载失败，请重试。')
}

export function readHobbies() {
  return request<HobbyData>('/api/hobbies', '爱好记录加载失败，请重试。')
}

export function readMoments() {
  return request<MomentsData>('/api/moments', '重要时刻加载失败，请重试。')
}

export function useLibraryRecords<T>(read: () => Read<T>) {
  const data = shallowRef<T>()
  const loadingError = ref('')
  const error = ref('')
  const formError = ref('')
  const saving = ref(false)

  async function load() {
    loadingError.value = ''
    const reading = read()
    // Reopening a page shows what it showed before at once; the latest replaces it when it arrives.
    data.value ??= reading.last
    try {
      data.value = await reading
    } catch (cause) {
      loadingError.value = (cause as Error).message
    }
  }

  // A save from a form dialog passes `formError`, so its failure shows in the dialog that stays open.
  async function submit(save: () => Promise<void>, failure = error) {
    if (saving.value) return
    saving.value = true
    failure.value = ''
    try {
      await save()
      await load()
    } catch (cause) {
      failure.value = (cause as Error).message
    } finally {
      saving.value = false
    }
  }

  onMounted(load)
  return { data, loadingError, error, formError, saving, load, submit }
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
  if (file.size > 8 * 1024 * 1024) return Promise.reject(new Error('图片最大支持 8 MB。'))
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = () => reject(new Error('无法读取图片，请重新选择。'))
    reader.onload = () => resolve({ name: file.name, data: String(reader.result).split(',')[1] ?? '' })
    reader.readAsDataURL(file)
  })
}

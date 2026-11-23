import { request } from './api'
import { saveRecord } from './planning'

export interface HealthActivity {
  scheduleId: number
  name: string
  originalDate: string
  date: string
  performedOn: string | null
  minutes: number | null
  cancelled?: true
}

export interface HealthRecord {
  id: number | null
  date: string
  kind: 'weight' | 'sleep' | 'exercise'
  name: string
  value: number
  scheduleId?: number
  originalDate?: string
  scheduledDate?: string
}

interface Schedule {
  id: number
  name: string
  startsOn: string
  intervalDays: number
  endsOn: string | null
}

interface HealthData {
  today: string
  date: string
  records: HealthRecord[]
  schedules: Schedule[]
  activities: HealthActivity[]
}

export const healthKinds = { weight: '体重', sleep: '睡眠', exercise: '运动' }
export const intervals: Record<number, string> = { 0: '单次', 1: '每天', 7: '每周' }

export function healthValue(record: HealthRecord) {
  return record.kind === 'weight' ? `${record.value / 100} 公斤` : `${record.value} 分钟`
}

export function readHealth(date?: string) {
  return request<HealthData>(`/api/health-records${date ? `?date=${encodeURIComponent(date)}` : ''}`, '健康记录加载失败，请重试。')
}

export function saveHealthRecord(draft: { date: string; value: number; kind?: HealthRecord['kind']; name?: string }, id?: number) {
  return saveRecord<HealthRecord>('/api/health-records', draft, id)
}

export function saveSchedule(draft: Omit<Schedule, 'id'> | Pick<Schedule, 'endsOn'>, id?: number) {
  return saveRecord<Schedule>('/api/health-schedules', draft, id)
}

type OccurrenceKey = Pick<HealthActivity, 'scheduleId' | 'originalDate'>

function writeOccurrence(activity: OccurrenceKey, changes: object, failure: string) {
  return request<HealthActivity>('/api/health-occurrence', failure, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ scheduleId: activity.scheduleId, originalDate: activity.originalDate, ...changes }),
  }, true)
}

export function saveOccurrence(activity: OccurrenceKey, changes: {
  date?: string; performedOn?: string; minutes?: number
}) {
  return writeOccurrence(activity, changes, '保存失败，请重试。')
}

export function deleteOccurrence(activity: OccurrenceKey, operation: 'delete-result' | 'delete-occurrence') {
  return writeOccurrence(activity, { operation }, '删除失败，请重试。')
}

export function activityLink(activity: HealthActivity) {
  return { name: 'health', query: { date: activity.date, activity: activity.scheduleId, occurrence: activity.originalDate } }
}

import { request } from './api'
import { t } from './i18n'
import type { MessageKey } from './i18n'
import { formatMinutes, formatNumber } from './i18n/format'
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
  kind: typeof healthKinds[number]
  name: string
  value: number
  scheduleId?: number
  originalDate?: string
  scheduledDate?: string
}

export interface HealthSchedule {
  id: number
  name: string
  startsOn: string
  intervalDays: typeof intervals[number]
  endsOn: string | null
}

interface HealthData {
  today: string
  date: string
  records: HealthRecord[]
  schedules: HealthSchedule[]
  activities: HealthActivity[]
}

export const healthKinds = ['weight', 'sleep', 'exercise'] as const
export const intervals = [0, 1, 7] as const

/** The figure and, for a weight, its unit; a time carries its units inside. */
export function healthValue(record: Pick<HealthRecord, 'kind' | 'value'>): { value: string; label?: string } {
  return record.kind === 'weight' ? { value: formatNumber(record.value / 100), label: t('unit.kilograms') } : { value: formatMinutes(record.value) }
}

export function readHealth(date?: string) {
  return request<HealthData>(`/api/health-records${date ? `?date=${encodeURIComponent(date)}` : ''}`, 'failed.load')
}

export function saveHealthRecord(draft: { date: string; value: number; kind?: HealthRecord['kind']; name?: string }, id: number) {
  return saveRecord<HealthRecord & { id: number }>('health-records', draft, id)
}

export function saveSchedule(draft: (Omit<HealthSchedule, 'id' | 'intervalDays'> & { intervalDays: number }) | Pick<HealthSchedule, 'endsOn'>, id: number) {
  return saveRecord<HealthSchedule>('health-schedules', draft, id)
}

type OccurrenceKey = Pick<HealthActivity, 'scheduleId' | 'originalDate'>

function writeOccurrence(activity: OccurrenceKey, changes: object, failure: MessageKey) {
  return request<HealthActivity>('/api/health-occurrence', failure, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ scheduleId: activity.scheduleId, originalDate: activity.originalDate, ...changes }),
  }, true)
}

export function saveOccurrence(activity: OccurrenceKey, changes: {
  date?: string; performedOn?: string; minutes?: number
}) {
  return writeOccurrence(activity, changes, 'failed.save')
}

export function deleteOccurrence(activity: OccurrenceKey, operation: 'delete-result' | 'delete-occurrence') {
  return writeOccurrence(activity, { operation }, 'failed.delete')
}

/** Whether a schedule plans something for the day, by the rule of the server. */
export function occursOn({ startsOn, intervalDays, endsOn }: Pick<HealthSchedule, 'startsOn' | 'endsOn'> & { intervalDays: number }, day: string) {
  if (day < startsOn || (endsOn && day > endsOn)) return false
  return intervalDays ? (Date.parse(day) - Date.parse(startsOn)) / 86_400_000 % intervalDays === 0 : day === startsOn
}

const sameOccurrence = (first: Partial<OccurrenceKey>) => (second: Partial<OccurrenceKey>) => (
  first.scheduleId === second.scheduleId && first.originalDate === second.originalDate
)

/** Shows a changed activity among those of a day, which it may have left. */
export function putActivity(activities: HealthActivity[], changed: HealthActivity, day: string) {
  const index = activities.findIndex(sameOccurrence(changed))
  const stays = !changed.cancelled && changed.date === day
  if (index !== -1) activities.splice(index, 1, ...(stays ? [changed] : []))
  else if (stays) activities.push(changed)
}

/** Shows what came of an activity among the records, which run from the newest to the oldest. */
export function putResult(records: HealthRecord[], { scheduleId, originalDate, name, date: scheduledDate, performedOn, minutes }: HealthActivity) {
  const index = records.findIndex(sameOccurrence({ scheduleId, originalDate }))
  if (index !== -1) records.splice(index, 1)
  if (!performedOn || minutes === null) return
  const before = records.findIndex(({ date }) => date < performedOn)
  records.splice(before === -1 ? records.length : before, 0, { id: null, date: performedOn, kind: 'exercise', name, value: minutes, scheduleId, originalDate, scheduledDate })
}

export function activityLink(activity: HealthActivity) {
  return { name: 'health', query: { date: activity.date, activity: activity.scheduleId, occurrence: activity.originalDate } }
}

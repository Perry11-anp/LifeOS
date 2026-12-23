import { computed } from 'vue'
import { locale, t } from './index'

// Dates travel as YYYY-MM-DD and months as YYYY-MM. They are calendar dates without a time zone, so they are read and
// shown in UTC and never shift by a day.

function utc(date: string) {
  return new Date(`${date.length === 7 ? `${date}-01` : date}T00:00:00Z`)
}

function dateFormat(options: Intl.DateTimeFormatOptions) {
  return computed(() => new Intl.DateTimeFormat(locale.value, { timeZone: 'UTC', ...options }))
}

const formats = {
  day: dateFormat({ month: 'short', day: 'numeric' }),
  dayWithYear: dateFormat({ year: 'numeric', month: 'short', day: 'numeric' }),
  full: dateFormat({ dateStyle: 'full' }),
  // "十二月" is the long form in Chinese; people read 12月.
  month: computed(() => new Intl.DateTimeFormat(locale.value, { timeZone: 'UTC', month: locale.value === 'zh-CN' ? 'short' : 'long' })),
  monthWithYear: dateFormat({ year: 'numeric', month: 'long' }),
  shortMonth: dateFormat({ month: 'short' }),
}

/** "12月22日" or "Dec 22"; a date outside this year also shows its year. */
export function formatDate(date: string) {
  const sameYear = date.startsWith(`${new Date().getFullYear()}-`)
  return (sameYear ? formats.day : formats.dayWithYear).value.format(utc(date))
}

/** "2026年12月23日星期三" or "Wednesday, December 23, 2026". */
export function formatFullDate(date: string) {
  return formats.full.value.format(utc(date))
}

/** "2026年12月" or "December 2026". */
export function formatMonth(month: string) {
  return formats.monthWithYear.value.format(utc(month))
}

/** "2026年" or "2026". */
export function formatYear(year: number) {
  return t('unit.year', { year })
}

/** "12月" or "December". */
export function monthName(month: string) {
  return formats.month.value.format(utc(month))
}

export function shortMonthName(month: string) {
  return formats.shortMonth.value.format(utc(month))
}

export function formatDateTime(value: string) {
  return new Date(value).toLocaleString(locale.value, { dateStyle: 'medium', timeStyle: 'short' })
}

export function formatNumber(value: number) {
  return value.toLocaleString(locale.value, { maximumFractionDigits: 2 })
}

/** "7 小时 15 分" or "7h 15m". */
export function formatMinutes(minutes: number) {
  const hours = Math.floor(minutes / 60)
  const rest = Math.round(minutes % 60)
  if (!hours) return t('unit.minutes', { n: rest })
  return rest ? t('unit.hoursMinutes', { hours, minutes: rest }) : t('unit.hours', { n: hours })
}

function deviceDay() {
  const now = new Date()
  return [now.getFullYear(), String(now.getMonth() + 1).padStart(2, '0'), String(now.getDate()).padStart(2, '0')].join('-')
}

let known: { server: string; device: string } | undefined

/** The server sorts records into days, so its day counts. In another time zone it differs from the day of this device. */
export function knowToday(server: string) {
  known = { server, device: deviceDay() }
}

/** The server's day as last heard; after midnight, until it is heard again, the day of this device. */
export function today() {
  const device = deviceDay()
  return known?.device === device ? known.server : device
}

export function addDays(date: string, days: number) {
  const day = utc(date)
  day.setUTCDate(day.getUTCDate() + days)
  return day.toISOString().slice(0, 10)
}

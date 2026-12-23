import { t } from './i18n'
import { addDays, today } from './i18n/format'

/** Offered above a calendar when something is planned: soon, and after the weekend. */
export function scheduleShortcuts() {
  const now = today()
  const weekday = new Date(`${now}T00:00:00Z`).getUTCDay()
  return [
    { label: t('date.today'), value: now },
    { label: t('date.tomorrow'), value: addDays(now, 1) },
    { label: t('date.nextWeek'), value: addDays(now, (8 - weekday) % 7 || 7) },
  ]
}

/** Offered when something that happened is recorded. */
export function recordShortcuts() {
  const now = today()
  return [
    { label: t('date.today'), value: now },
    { label: t('date.yesterday'), value: addDays(now, -1) },
  ]
}

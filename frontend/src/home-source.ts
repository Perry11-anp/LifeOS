import { watch } from 'vue'
import type { WatchSource } from 'vue'
import { useRoute } from 'vue-router'

const originKey = 'lifeosDailyPlanOrigin'
export const dailyPlanSourceKey = 'lifeosDailyPlanSource'
export const dashboardRecordKey = 'lifeosDashboardRecord'

interface DailyPlanOrigin {
  date?: string
  destination: string
  focusId: string
  scrollY: number
}

export function rememberDailyPlanOrigin(date: string | undefined, destination: string, focusId: string) {
  window.history.replaceState({
    ...window.history.state,
    [originKey]: { date, destination, focusId, scrollY: window.scrollY },
  }, '')
}

export function readDailyPlanOrigin(): DailyPlanOrigin | undefined {
  return window.history.state?.[originKey] ?? undefined
}

export function clearDailyPlanOrigin() {
  if (!readDailyPlanOrigin()) return
  window.history.replaceState({ ...window.history.state, [originKey]: null }, '')
}

export function restoreDailyPlanOrigin(origin: DailyPlanOrigin) {
  window.scrollTo({ top: origin.scrollY, behavior: 'instant' })
  document.getElementById(origin.focusId)?.focus({ preventScroll: true })
}

export function focusInitialDashboardRecord(heading: WatchSource<HTMLElement | null>) {
  const state = window.history.state
  if (state?.[dailyPlanSourceKey] !== true && state?.[dashboardRecordKey] !== true) return
  const route = useRoute()
  const entryPath = route.fullPath
  watch([heading, () => route.fullPath], ([element, path]) => {
    if (!element || path !== entryPath) return
    element.scrollIntoView({ block: 'start', behavior: 'instant' })
    element.focus({ preventScroll: true })
  }, { flush: 'post', once: true })
}

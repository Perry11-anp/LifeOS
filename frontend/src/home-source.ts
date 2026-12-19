const originKey = 'lifeosDailyPlanOrigin'
export const dailyPlanSourceKey = 'lifeosDailyPlanSource'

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

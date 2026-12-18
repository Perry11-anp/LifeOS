const dateFormat = new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' })

/** 2026-12-18 → 2026年12月18日 */
export function formatDate(date: string) {
  return dateFormat.format(new Date(`${date}T00:00:00Z`))
}

import { ref } from 'vue'

const focusable = 'a[href], button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])'

function firstShown(root: Element | null | undefined, selector: string) {
  if (!root?.isConnected) return undefined
  return [...root.querySelectorAll<HTMLElement>(selector)].find((element) => element.getClientRects().length > 0)
}

// Call just before a deleted record leaves the page. Once its control is gone, focus moves to the first control of
// the next row, else the previous row, else the nearest heading still shown, unless the user has already moved
// focus somewhere else (DESIGN.md §5).
export function focusNearbyWhenGone(control: HTMLElement) {
  const row = control.closest('li, tr, article')
  const rows = row ? [row.nextElementSibling, row.previousElementSibling].filter((item) => item?.tagName === row.tagName) : []
  const ancestors: Element[] = []
  for (let node = control.parentElement; node; node = node.parentElement) ancestors.push(node)
  const observer = new MutationObserver(() => {
    if (control.isConnected) return
    observer.disconnect()
    if (document.activeElement && document.activeElement !== document.body) return
    const next = row?.isConnected ? undefined : rows.map((item) => firstShown(item, focusable)).find(Boolean)
    if (next) return next.focus()
    for (const node of ancestors) {
      const heading = firstShown(node, 'h1, h2, h3')
      if (!heading) continue
      if (!heading.hasAttribute('tabindex')) heading.tabIndex = -1
      return heading.focus()
    }
  })
  observer.observe(document.body, { childList: true, subtree: true })
  window.setTimeout(() => observer.disconnect(), 10_000)
}

/** Runs one change from a part of a record page at a time: focus stays near a row the change removes, `after`
 * reads the records again, and a failure is kept in `error`. */
export function useChange(after?: () => Promise<unknown>) {
  const busy = ref(false)
  const error = ref('')
  async function run(work: () => Promise<unknown>) {
    if (busy.value) return
    busy.value = true
    error.value = ''
    const trigger = document.activeElement
    try {
      if (trigger instanceof HTMLElement) focusNearbyWhenGone(trigger)
      await work()
      await after?.()
    } catch (cause) {
      error.value = (cause as Error).message
    } finally {
      busy.value = false
    }
  }
  return { busy, error, run }
}

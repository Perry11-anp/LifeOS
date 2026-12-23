import { computed, onMounted, ref, shallowRef } from 'vue'
import type { Read } from '@/api'
import { toast } from '@/components/ui/toast'

/** Saving one thing at a time, and saying why when it fails. `after` runs once it is saved, usually to read again. */
export function useSaving(after?: () => Promise<unknown>) {
  const formError = ref('')
  const saving = ref(false)

  async function run(work: () => Promise<unknown>, failed: (message: string) => void) {
    if (saving.value) return false
    saving.value = true
    try {
      await work()
      await after?.()
      return true
    } catch (cause) {
      failed((cause as Error).message)
      return false
    } finally {
      saving.value = false
    }
  }

  /** From a form in a dialog: the reason of a failure shows there, next to what was typed. */
  function save(work: () => Promise<unknown>) {
    formError.value = ''
    return run(work, (message) => { formError.value = message })
  }

  /** From a button in the page: the reason of a failure shows in a toast. */
  function change(work: () => Promise<unknown>) {
    return run(work, (message) => toast(message, { error: true }))
  }

  return { formError, saving, save, change }
}

/** One field of the record being looked at, changed in the page: it shows at once, is saved behind it, and goes back when that fails. */
export function useChoice<R extends { id: number }, K extends keyof R>(record: () => R | undefined, field: K, save: (id: number, value: R[K]) => Promise<unknown>) {
  const chosen = shallowRef<{ id: number; value: R[K] }>()
  return computed<R[K]>({
    // Its control only stands on the page together with the record.
    get: () => chosen.value && chosen.value.id === record()?.id ? chosen.value.value : record()?.[field] as R[K],
    set: async (value) => {
      const { id } = record()!
      chosen.value = { id, value }
      await save(id, value)
      chosen.value = undefined
    },
  })
}

/**
 * The data of one page: reading it, saving from a form and changing it directly. `immediate: false` waits for `load`.
 * Watch it as `() => data.value`: together with other sources, a shallow ref would run the watcher when nothing changed.
 */
export function useRecords<T>(read: () => Read<T>, { immediate = true } = {}) {
  const data = shallowRef<T>()
  const loadError = ref('')
  let latest = 0

  async function load() {
    const sequence = ++latest
    loadError.value = ''
    const reading = read()
    // Reopening a page shows what it showed before at once; the latest replaces it when it arrives.
    data.value ??= reading.last
    try {
      const result = await reading
      if (sequence === latest) data.value = result
    } catch (cause) {
      if (sequence === latest) loadError.value = (cause as Error).message
    }
  }

  if (immediate) onMounted(load)
  return { data, loadError, load, ...useSaving(load) }
}

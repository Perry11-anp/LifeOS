import { computed, nextTick, onMounted, onScopeDispose, reactive, ref, shallowRef, watch } from 'vue'
import type { Ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { Read } from '@/api'
import { toast } from '@/components/ui/toast'
import { namesLostRecord, sameRecord, withRealIds } from '@/new-records'

/** Saving one thing at a time while its form waits, and saying why when it fails. `after` runs once it is saved. */
export function useSaving(after: () => Promise<unknown>) {
  const formError = ref('')
  const saving = ref(false)

  async function save(work: () => Promise<unknown>) {
    if (saving.value) return false
    saving.value = true
    formError.value = ''
    try {
      await work()
      await after()
      return true
    } catch (cause) {
      formError.value = (cause as Error).message
      return false
    } finally {
      saving.value = false
    }
  }

  return { formError, saving, save }
}

/**
 * A form in a dialog: open while it holds a draft. It closes when it is sent; when the save fails it opens again as it
 * was, with the reason. `wait` keeps it open until the save is done, for what the page cannot show before.
 */
export function useForm<F extends object>() {
  const draft = ref() as Ref<F | undefined>
  const error = ref('')
  const busy = ref(false)
  let left = false
  onScopeDispose(() => { left = true })

  function open(values: F) {
    error.value = ''
    draft.value = values
  }
  function close() {
    draft.value = undefined
  }

  async function send(work: () => Promise<unknown>, { wait = false } = {}) {
    if (busy.value) return
    const sent = draft.value
    error.value = ''
    if (wait) busy.value = true
    else close()
    try {
      await work()
      if (wait) close()
    } catch (cause) {
      const { message } = cause as Error
      await nextTick() // Going back to the address before closes what is open.
      if (left || (draft.value && draft.value !== sent)) toast(message, { error: true })
      else {
        draft.value = sent
        error.value = message
      }
    } finally {
      busy.value = false
    }
  }

  return reactive({ draft, error, busy, open, close, send }) as {
    draft: F | undefined; error: string; busy: boolean; open: typeof open; close: typeof close; send: typeof send
  }
}

type Edit<T> = (data: T) => void

/**
 * The data of one page: reading it and changing it. `immediate: false` waits for `load`.
 * Watch it as `() => data.value`: together with other sources, a shallow ref would run the watcher when nothing changed.
 */
export function useRecords<T extends object>(read: () => Read<T>, { immediate = true } = {}) {
  const router = useRouter()
  const saved = shallowRef<T>()
  const loadError = ref('')
  let latest = 0
  let reading: Read<T> | undefined

  // What was changed since the last read. The page shows the data with these edits until a read that includes them is in.
  const edits = shallowRef<{ edit: Edit<T>; saved: boolean }[]>([])
  const data = computed(() => {
    if (!saved.value || !edits.value.length) return saved.value
    const copy = JSON.parse(JSON.stringify(saved.value)) as T
    for (const { edit } of edits.value) edit(copy)
    return JSON.parse(withRealIds(JSON.stringify(copy))) as T
  })

  // Opened again before a save is back, the page still shows what was changed.
  onScopeDispose(() => { if (edits.value.length && data.value) reading?.keep?.(data.value) })

  function show(edit: Edit<T>, isSaved = false) {
    const shown = { edit, saved: isSaved }
    edits.value = [...edits.value, shown]
    return shown
  }

  /** Reads again. `edit` shows a change that is saved already until the read is in. */
  function load(edit?: Edit<T>) {
    if (edit) show(edit, true)
    return reload(Boolean(edit))
  }

  // Quiet after a change: the page shows it already, so a read that fails is no reason to put an error in its place.
  async function reload(quiet: boolean) {
    const sequence = ++latest
    loadError.value = ''
    reading = read()
    // Reopening a page shows what it showed before at once; the latest replaces it when it arrives.
    saved.value ??= reading.last
    try {
      const result = await reading
      if (sequence !== latest) return
      edits.value = edits.value.filter((item) => !item.saved)
      saved.value = result
    } catch (cause) {
      if (sequence === latest && !quiet) loadError.value = (cause as Error).message
    }
  }

  /** Shows a change at once and saves it behind the page. When that fails the change is taken back, and the error passed on. */
  async function apply(work: () => Promise<unknown>, edit: Edit<T>) {
    const shown = show(edit)
    const { path, query } = router.currentRoute.value
    try {
      await work()
    } catch (cause) {
      edits.value = edits.value.filter((item) => item !== shown)
      if (namesLostRecord(router.currentRoute.value.fullPath)) {
        // Back to where it was made, without the `new` that would open an empty form.
        await router.replace({ path, query: JSON.parse(withRealIds(JSON.stringify({ ...query, new: undefined }))) })
      }
      void reload(true) // Part of it may have been saved.
      throw cause
    }
    shown.saved = true
    const { fullPath } = router.currentRoute.value
    if (withRealIds(fullPath) !== fullPath) await router.replace(withRealIds(fullPath))
    await reload(true)
  }

  /** The same from a button in the page: the reason of a failure shows in a toast. */
  async function change(work: () => Promise<unknown>, edit: Edit<T>) {
    try {
      await apply(work, edit)
      return true
    } catch (cause) {
      toast((cause as Error).message, { error: true })
      return false
    }
  }

  if (immediate) onMounted(() => load())
  return { data, loadError, load, apply, change }
}

/** What a page hands to the parts that change its data. */
export type Records<T extends object> = Pick<ReturnType<typeof useRecords<T>>, 'load' | 'apply' | 'change'>

/** Runs when the address names something else by one of these, and not when a new record gets its real id there. */
export function watchRecords(names: string[], changed: () => void) {
  const route = useRoute()
  watch(() => names.map((name) => route.query[name]), (now, before) => {
    if (now.some((value, index) => value !== before[index] && !sameRecord(value, before[index]))) changed()
  })
}

/**
 * Edits for the above. `put` changes a record in a list or adds it at the end; with `newest`, in a list that runs from
 * the newest to the oldest, where its date belongs.
 */
export function put<R extends { id: number | null }>(list: R[], record: Partial<R> & Pick<R, 'id'>, newest?: (item: R) => string) {
  const index = list.findIndex(({ id }) => sameRecord(id, record.id))
  const [before] = index === -1 ? [] : list.splice(index, 1)
  const after = { ...before, ...record } as R
  const at = !newest || (before && newest(before) === newest(after)) ? index : list.findIndex((item) => newest(item) <= newest(after))
  list.splice(at === -1 ? list.length : at, 0, after)
}

export function drop<R extends { id: number | null }>(list: R[], id: number) {
  const index = list.findIndex((item) => sameRecord(item.id, id))
  if (index !== -1) list.splice(index, 1)
}

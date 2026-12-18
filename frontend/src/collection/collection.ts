import { computed, ref } from 'vue'
import type { Component, Ref } from 'vue'
import type { LocationQuery, RouteLocationRaw } from 'vue-router'
import { readCollectionPages } from '../page/pages'
import type { PageSummary } from '../page/pages'
import { readViewSettings, saveView, viewSettings } from '../settings'
import { confirmDanger } from '../ui/confirm'
import { focusNearbyWhenGone } from '../ui/focus'
import type { TagColor } from '../ui/TagLabel.vue'
import { announce } from '../ui/toast'

export type ViewType = 'table' | 'board' | 'gallery' | 'list'
export const viewLabels: Record<ViewType, string> = { table: '表格', board: '看板', gallery: '画廊', list: '列表' }

export interface Row {
  id: number
  title: string
}

export interface ViewSettings {
  type: ViewType
  sort: { field: string; descending: boolean } | null
  hidden: string[]
}

export interface Choice {
  value: number | string
  label: string
  detail?: string
  to?: RouteLocationRaw
}

export interface Field<R extends Row = Row> {
  key: string
  label: string
  type: 'text' | 'longText' | 'date' | 'number' | 'select' | 'relation' | 'links' | 'progress'
  // Worked out from the record or other data; such a field is shown, not edited. Declared as a method so one
  // database's fields also count as fields of the general record type.
  value?(row: R): unknown
  options?: { value: string; label: string; color: TagColor }[]
  // What a select or relation can be set to when it depends on other data, such as the dreams an annual goal can
  // serve or the months of the plan's year.
  choices?(row: R): Choice[]
  // For a list of records pointing at this one: points the chosen one at this record, or with null unlinks it.
  link?(id: Choice['value'], row: R | null): Promise<unknown>
  // A link under the field on the record page for adding a related record.
  add?(row: R): { label: string; to: RouteLocationRaw }
  // A record-page editor for fields with their own behaviour, such as links to other records.
  editor?: Component
}

export interface Progress {
  completed: number
  total: number
  unit: string
  // Shown in place of the count, such as "已完成" for a goal without a number.
  text?: string
}

/** One database: how its records load and save, the fields they show and the views it offers. */
export interface Collection<R extends Row = Row> {
  name: string
  module: string
  // A module's further database is addressed under the module by its name: `/annual-plan/month-goals/5`.
  path?: string
  label: string
  noun: string
  fields: Field<R>[]
  views: ViewType[]
  defaultView: ViewSettings
  group?: string
  deleteDetails?: string
  load(): Promise<R[]>
  create(title: string): Promise<R>
  update(id: number, change: Partial<R>): Promise<Partial<R>>
  remove(id: number): Promise<unknown>
}

export function fieldValue<R extends Row>(field: Field<R>, row: R): unknown {
  return field.value ? field.value(row) : (row as unknown as Record<string, unknown>)[field.key]
}

export function hasValue<R extends Row>(field: Field<R>, row: R) {
  const value = fieldValue(field, row)
  return value !== null && value !== undefined && value !== ''
}

export function isEditable<R extends Row>(field: Field<R>): field is Field<R> & { type: 'text' | 'longText' | 'date' | 'number' } {
  return !field.value && ['text', 'longText', 'date', 'number'].includes(field.type)
}

/** What a select or relation can be set to; computed fields have none. */
export function choicesOf<R extends Row>(field: Field<R>, row: R): Choice[] | undefined {
  return field.value ? undefined : field.choices?.(row) ?? field.options
}

/** A record's own page. The page's other address parts, such as the plan year, go with it. */
export function recordRoute(collection: Collection, id: number | 'new', query: LocationQuery = {}): RouteLocationRaw {
  const { peek: _peek, ...rest } = query
  return { name: collection.module, params: collection.path ? { collection: collection.path, id } : { id }, query: rest }
}

// Sorting compares what a field shows: options in their listed order, progress by share done, empty values last.
function sortKey<R extends Row>(field: Field<R>, row: R): string | number | null {
  const value = fieldValue(field, row)
  if (value === null || value === undefined || value === '') return null
  if (field.type === 'progress') return (value as Progress).completed / Math.max((value as Progress).total, 1)
  if (field.options) return field.options.findIndex((option) => option.value === value)
  if (field.choices) return field.choices(row).find((choice) => choice.value === value)?.label ?? null
  return String(value)
}

const collator = new Intl.Collator('zh-CN', { numeric: true })

export function sortRows<R extends Row>(rows: R[], field: Field<R>, descending: boolean) {
  return rows.map((row) => ({ row, key: sortKey(field, row) })).sort((a, b) => {
    if (a.key === null || b.key === null) return a.key === b.key ? 0 : a.key === null ? 1 : -1
    const order = typeof a.key === 'number' ? a.key - (b.key as number) : collator.compare(a.key, b.key as string)
    return descending ? -order : order
  }).map(({ row }) => row)
}

function createStore<R extends Row>(collection: Collection<R>) {
  const rows = ref([]) as Ref<R[]>
  const pages = ref<Record<string, PageSummary>>({})
  const loaded = ref(false)
  const loading = ref(false)
  const error = ref('')
  const view = computed<ViewSettings>(() => ({ ...collection.defaultView, ...viewSettings[collection.name] }))

  async function load() {
    loading.value = true
    error.value = ''
    try {
      const [records, summaries] = await Promise.all([
        collection.load(), readCollectionPages(collection.name), readViewSettings(),
      ])
      rows.value = records
      pages.value = summaries
      loaded.value = true
    } catch (cause) {
      error.value = (cause as Error).message
    } finally {
      loading.value = false
    }
  }

  // Shown at once, then confirmed by the server; a failure puts the previous values back and is reported.
  async function update(id: number, change: Partial<R>) {
    const row = rows.value.find((item) => item.id === id)
    if (!row) return
    const previous = Object.fromEntries(Object.keys(change).map((key) => [key, row[key as keyof R]])) as Partial<R>
    Object.assign(row, change)
    try {
      Object.assign(row, await collection.update(id, change))
    } catch (cause) {
      Object.assign(row, previous)
      throw cause
    }
  }

  async function create(title: string) {
    const row = await collection.create(title)
    rows.value.push(row)
    return row
  }

  function forget(id: number) {
    rows.value = rows.value.filter((row) => row.id !== id)
  }

  function setView(change: Partial<ViewSettings>) {
    void saveView(collection.name, { ...view.value, ...change })
  }

  return { collection, rows, pages, loaded, loading, error, view, load, update, create, forget, setView }
}

export type CollectionStore<R extends Row = Row> = ReturnType<typeof createStore<R>>
const stores = new Map<string, CollectionStore>()

/** The one store per database, shared by its module page, the record peek and full record pages. */
export function useCollection<R extends Row>(collection: Collection<R>): CollectionStore<R> {
  let store = stores.get(collection.name) as CollectionStore<R> | undefined
  if (!store) {
    store = createStore(collection)
    stores.set(collection.name, store as unknown as CollectionStore)
  }
  return store
}

export function defineCollection<R extends Row>(collection: Collection<R>) {
  return collection
}

/** One request for a module's databases that load together, such as a plan's goals and month goals. Another key,
 * such as another year, starts a new request. */
export function sharedRequest<T>(read: () => Promise<T>, key = () => '') {
  let pending: { key: string; data: Promise<T> } | undefined
  return () => {
    if (pending?.key !== key()) {
      const data = read()
      pending = { key: key(), data }
      data.finally(() => { if (pending?.data === data) pending = undefined }).catch(() => {})
    }
    return pending.data
  }
}

/** Records that keep their title as `name`, such as projects and contacts. */
export const named = <T extends { name: string }>(record: T) => ({ ...record, title: record.name })

export function renamed<R extends Row>({ title, ...change }: Partial<R>) {
  return title === undefined ? change : { ...change, name: title }
}

/** Asks before deleting, then removes the record and moves focus to its neighbour (DESIGN.md §5). A page showing
 * the record passes `leave`, which runs before the record disappears. */
export async function deleteRecord<R extends Row>(store: CollectionStore<R>, row: R, leave?: () => void) {
  const trigger = document.activeElement instanceof HTMLElement ? document.activeElement : undefined
  const { collection } = store
  const confirmed = await confirmDanger({
    title: `删除「${row.title}」？`,
    details: ['删除后无法恢复，页面正文和图片会一起删除。', ...collection.deleteDetails ? [collection.deleteDetails] : []],
    action: `删除${collection.noun}`,
    run: () => collection.remove(row.id),
  })
  if (!confirmed) return false
  if (trigger) focusNearbyWhenGone(trigger)
  leave?.()
  store.forget(row.id)
  void announce(`已删除「${row.title}」。`)
  return true
}

export function recordMenu<R extends Row>(store: CollectionStore<R>, row: R) {
  return [{ label: `删除${store.collection.noun}`, danger: true, run: () => void deleteRecord(store, row) }]
}

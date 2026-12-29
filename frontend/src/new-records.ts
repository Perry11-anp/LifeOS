/**
 * A new record shows before it is saved. Until the server has given it an id it goes by a passing one, and whatever is
 * saved about it meanwhile waits for the real id.
 */
import { shallowReactive } from 'vue'

/** What the server keeps records of, as in /api/actions. Ids are only unique within one of these. */
export type Resource = 'actions' | 'annual-goals' | 'career-communications' | 'career-contacts' | 'career-projects' | 'career-todos' | 'dreams'
  | 'health-records' | 'health-schedules' | 'hobbies' | 'hobby-entries' | 'journal-entries' | 'learning-directions' | 'learning-resources' | 'moments' | 'month-goals'
  | 'skills' | 'wealth-items'

const lastRealId = -9_000_000_000_000
const passingIds = /-9\d{12}/g
let latestId = lastRealId
const creations = new Map<number, Promise<unknown>>()
const lost = new Set<number>()
const realIds = shallowReactive(new Map<number, number>())
const firstIds = new Map<string, number>()

export function newId() {
  return --latestId
}

/** Whether a record of this id has yet to be created. */
export function isNew(id: number) {
  return id < lastRealId && !creations.has(id)
}

/** Remembers which record a passing id stands for once its creation answers. */
export function createAs<T extends { id: number }>(resource: Resource, id: number, creating: Promise<T>): Promise<T> {
  const creation = creating.then((record) => {
    firstIds.set(`${resource}/${record.id}`, id)
    realIds.set(id, record.id)
    return record
  })
  creations.set(id, creation)
  creation.catch(() => lost.add(id))
  return creation
}

/** Settles when every record named in the text by a passing id has been created; nothing to wait for without one. */
export function afterCreating(text: string) {
  const ids = text.match(passingIds)
  return ids && Promise.all(ids.map((id) => creations.get(Number(id))))
}

export function withRealIds(text: string) {
  return text.replace(passingIds, (id) => String(realIds.get(Number(id)) ?? id))
}

/** Whether the text names a record that could not be created. */
export function namesLostRecord(text: string) {
  return text.match(passingIds)?.some((id) => lost.has(Number(id))) ?? false
}

/** Whether two ids, such as one in a list and one from an address, are of one record. It may go by its passing id in either. */
export function sameRecord(first: unknown, second: unknown) {
  const [one, other] = [first, second].map((id) => realIds.get(Number(id)) ?? Number(id))
  return one === other
}

/** The key of a record in a list. It stays the same when the real id arrives, so that what is open in its row stays open. */
export function recordKey(resource: Resource, id: number) {
  return firstIds.get(`${resource}/${id}`) ?? id
}

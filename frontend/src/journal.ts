import { request } from './api'
import { t } from './i18n'
import { saveRecord } from './planning'

/** What an entry can hold beside its day, in the order it is asked. */
export const journalFields = ['feeling', 'wins', 'event', 'emotion', 'need', 'hope', 'other'] as const
export type JournalValues = Record<'date' | typeof journalFields[number], string>
export type JournalEntry = JournalValues & { id: number }

interface JournalData {
  today: string
  entries: JournalEntry[]
}

/** For the home page, which shows nothing of what was written. */
interface JournalSummary {
  today: string
  written: boolean
  monthCount: number
}

export function readJournal() {
  return request<JournalData>('/api/journal', 'failed.load')
}

export function readJournalSummary() {
  return request<JournalSummary>('/api/journal-summary', 'failed.load')
}

export function saveJournalEntry(values: JournalValues, id: number) {
  return saveRecord<JournalEntry>('journal-entries', values, id)
}

export function blankJournal(date: string): JournalValues {
  return { date, feeling: '', wins: '', event: '', emotion: '', need: '', hope: '', other: '' }
}

export function journalValues({ id: _id, ...values }: JournalEntry): JournalValues {
  return values
}

/** Whether both hold the same text for the same day. Spaces around it do not count: the server drops them. */
export function sameJournal(one: JournalValues, other: JournalValues) {
  return one.date === other.date && journalFields.every((field) => one[field].trim() === other[field].trim())
}

/** The values as the server keeps them. */
export function trimmedJournal(values: JournalValues): JournalValues {
  return Object.fromEntries(Object.entries(values).map(([field, value]) => [field, value.trim()])) as JournalValues
}

/**
 * Text written on top of `from` while the entry became `saved`, on another device for one. What only one side changed
 * is taken from that side; where both wrote, both are kept.
 */
export function mergeJournal(from: JournalValues, saved: JournalValues, written: JournalValues): JournalValues {
  const merged = { ...written, date: written.date === from.date ? saved.date : written.date }
  for (const field of journalFields) {
    const [theirs, mine] = [saved[field], written[field]]
    if (theirs === from[field] || mine.includes(theirs)) continue
    merged[field] = mine === from[field] || theirs.includes(mine) ? theirs : [theirs, mine].join(field === 'feeling' ? ' ' : '\n')
  }
  return merged
}

/** The entry as text to paste elsewhere. 其他 stays out of it: that part is for oneself. */
export function journalText(entry: JournalValues) {
  const lines = (value: string) => value.includes('\n') ? `\n${value}` : value
  return t('journal.text', Object.fromEntries(journalFields.map((field) => [field, lines(entry[field])])))
}

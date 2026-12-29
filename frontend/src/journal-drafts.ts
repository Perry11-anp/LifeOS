/**
 * What was written in the journal and not saved yet, by the day whose entry was open. It is kept on this device only, so
 * that a page the phone closed in the background does not take the text with it.
 */
import { shallowRef } from 'vue'
import { sameJournal } from './journal'
import type { JournalValues } from './journal'
import { readStored, store } from './lib/storage'

interface JournalDraft {
  /** The entry as it was saved when the writing began. */
  from: JournalValues
  values: JournalValues
}

const draftsKey = 'lifeos:journal-drafts'

function read(): Record<string, JournalDraft> {
  try {
    return JSON.parse(readStored(draftsKey) ?? '{}')
  } catch {
    return {}
  }
}

export const journalDrafts = shallowRef(read())

// Read again before every change: another tab may have kept a draft of another day.
function change(edit: (drafts: Record<string, JournalDraft>) => void) {
  const drafts = read()
  edit(drafts)
  journalDrafts.value = drafts
  store(draftsKey, Object.keys(drafts).length ? JSON.stringify(drafts) : null)
}

export function dropJournalDraft(day: string) {
  if (journalDrafts.value[day]) change((drafts) => { delete drafts[day] })
}

/** Keeps what differs from the saved entry; once nothing does, there is no draft. */
export function keepJournalDraft(day: string, from: JournalValues, values: JournalValues) {
  if (sameJournal(from, values)) dropJournalDraft(day)
  else change((drafts) => { drafts[day] = { from, values } })
}

/** Nothing written stays on a device that was signed out, or beside data that was replaced. */
export function forgetJournalDrafts() {
  change((drafts) => { for (const day of Object.keys(drafts)) delete drafts[day] })
}

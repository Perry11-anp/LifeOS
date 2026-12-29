import { forgetResponses, request } from './api'
import { forgetJournalDrafts } from './journal-drafts'
import { store } from './lib/storage'
import { navigation } from './navigation'
import type { PageName } from './navigation'

/** The pages that can show a summary on the home page: all but home and settings. */
export type SummaryModule = Exclude<PageName, 'home' | 'settings'>
export const summaryModules = navigation.map(({ name }) => name).filter((name): name is SummaryModule => name !== 'home' && name !== 'settings')

interface Settings {
  homeSummaries: SummaryModule[]
}

interface BackupPreview {
  formatVersion: number
  databaseVersion: number
  exportedAt: string
  confirmation: string
}

export function readSettings() {
  return request<Settings>('/api/settings', 'failed.load')
}

export async function saveSettings(homeSummaries: SummaryModule[]) {
  const saved = await request<Settings>('/api/settings', 'failed.save', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ homeSummaries }),
  }, true)
  // The home page then shows the boards chosen here, not the ones it kept from before.
  forgetResponses()
  return saved
}

/** What the server asks for before it clears everything, whatever the language of the page. */
const resetConfirmation = '重置所有信息'

export function resetAllData() {
  return request<Settings>('/api/settings/reset', 'failed.reset', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ confirmation: resetConfirmation }),
  }, true)
}

function uploadBackup(path: string, file: File, confirmation?: string) {
  const headers = new Headers({ 'Content-Type': 'application/octet-stream' })
  if (confirmation) headers.set('X-LifeOS-Backup-Confirmation', confirmation)
  return request<BackupPreview>(path, 'failed.backup', {
    method: 'POST',
    headers,
    body: file,
  }, true)
}

export function previewBackup(file: File) {
  return uploadBackup('/api/backup/preview', file)
}

export function restoreBackup(file: File, confirmation: string) {
  return uploadBackup('/api/backup/restore', file, confirmation)
}

export const restoreEventKey = 'lifeos:last-restore'

/** Drops the responses and drafts this tab kept and has other tabs reload, after a reset or restore replaced the data. */
export function notifyDataReplaced() {
  forgetResponses()
  forgetJournalDrafts()
  store(restoreEventKey, String(Date.now()))
}

import { reactive } from 'vue'
import { request } from './api'
import type { ViewSettings } from './collection/collection'
import { announce } from './ui/toast'

export const summaryModules = [
  { name: 'dreams', label: '人生理想', icon: 'sparkles' },
  { name: 'annual-plan', label: '年度计划', icon: 'target' },
  { name: 'career', label: '事业发展', icon: 'briefcase' },
  { name: 'health', label: '健康管理', icon: 'health' },
  { name: 'wealth', label: '财富管理', icon: 'wallet' },
  { name: 'practice', label: '刻意练习', icon: 'repeat' },
  { name: 'learning', label: '终身学习', icon: 'book' },
  { name: 'hobbies', label: '兴趣爱好', icon: 'palette' },
  { name: 'moments', label: '重要时刻', icon: 'star' },
] as const

export type SummaryModule = typeof summaryModules[number]['name']

interface Settings {
  homeSummaries: SummaryModule[]
  views: Record<string, ViewSettings>
}

interface BackupPreview {
  formatVersion: number
  databaseVersion: number
  exportedAt: string
  confirmation: string
}

export function readSettings() {
  return request<Settings>('/api/settings', '无法读取首页摘要设置，请重试。')
}

// Each database's remembered view, read once and saved in order so the last change wins.
export const viewSettings = reactive<Record<string, Partial<ViewSettings>>>({})
let viewsRead: Promise<void> | undefined
let viewSaves = Promise.resolve()

export function readViewSettings() {
  viewsRead ??= readSettings().then(({ views }) => { Object.assign(viewSettings, views) }, () => {
    viewsRead = undefined
  })
  return viewsRead
}

export function saveView(name: string, view: ViewSettings) {
  viewSettings[name] = view
  viewSaves = viewSaves.then(() => request('/api/settings', '', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ views: { [name]: view } }),
  })).then(() => undefined, () => { void announce('视图设置未能保存，刷新后会恢复原来的视图。') })
  return viewSaves
}

export function saveSettings(homeSummaries: SummaryModule[]) {
  return request<Settings>('/api/settings', '设置保存失败，请重试。', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ homeSummaries }),
  }, true)
}

export const resetConfirmation = '重置所有信息'

export function resetAllData(confirmation: string) {
  return request<Settings>('/api/settings/reset', '重置失败，请重试。', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ confirmation }),
  }, true)
}

function uploadBackup(path: string, file: File, confirmation?: string) {
  const headers = new Headers({ 'Content-Type': 'application/octet-stream' })
  if (confirmation) headers.set('X-LifeOS-Backup-Confirmation', confirmation)
  return request<BackupPreview>(path, '备份处理失败，请重试。', {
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

export function notifyDataReplaced() {
  viewsRead = undefined
  for (const name of Object.keys(viewSettings)) delete viewSettings[name]
  try {
    localStorage.setItem(restoreEventKey, String(Date.now()))
  } catch {
    // The initiating tab already displays the replaced data.
  }
}

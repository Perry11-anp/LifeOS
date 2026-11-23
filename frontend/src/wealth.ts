import { request } from './api'

export interface WealthItem {
  id: number
  name: string
  kind: 'asset' | 'liability'
}

export interface CashFlow {
  income: number | null
  expenses: number | null
}

export type Balances = Record<number, number>
export type ReviewOperation = 'carry' | 'draft' | 'confirm'

export interface WealthMonth extends CashFlow {
  month: string
  surplus: number | null
  draft: Balances | null
  confirmed: { balances: Balances; assets: number; liabilities: number; netWorth: number } | null
  canCarry: boolean
}

interface ConfirmedSummary {
  month: string
  netWorth: number
}

export interface WealthYear {
  year: number
  today: string
  items: WealthItem[]
  months: WealthMonth[]
  cashFlow: { income: number; expenses: number; surplus: number; recorded: number; missing: number[] }
  latestConfirmed: ConfirmedSummary | null
  yearEnd: number | null
  yearChange: number | null
}

export type WealthSummary = ConfirmedSummary | { month: null; netWorth: null }

const yuan = new Intl.NumberFormat('zh-CN', {
  style: 'currency',
  currency: 'CNY',
  maximumFractionDigits: 2,
  minimumFractionDigits: 2,
})

export function money(cents: number | null | undefined): string {
  return cents == null ? '—' : yuan.format(cents / 100)
}

export function moneyInput(cents: number | null | undefined): string {
  if (cents == null) return ''
  return cents % 100 === 0 ? String(cents / 100) : (cents / 100).toFixed(2)
}

export function parseAmount(input: string): number | null {
  const value = input.trim()
  if (!value) return null
  if (!/^[0-9]{1,10}(?:\.[0-9]{1,2})?$/.test(value)) {
    throw new Error('请输入 0 至 9,999,999,999.99 元，最多两位小数。')
  }
  const [units, fraction = ''] = value.split('.')
  return Number(units) * 100 + Number(fraction.padEnd(2, '0'))
}

export function monthNumber(month: string): number {
  return Number(month.slice(5))
}

export function monthLabel(month: string): string {
  return `${Number(month.slice(0, 4))} 年 ${monthNumber(month)} 月`
}

export function wealthMonthLink(month: string) {
  return { name: 'wealth', query: { month } }
}

export function readWealth(year?: number) {
  return request<WealthYear>(`/api/wealth${year === undefined ? '' : `?year=${year}`}`, '财富记录加载失败，请重试。')
}

export function readWealthSummary() {
  return request<WealthSummary>('/api/wealth-summary', '财富摘要加载失败，请重试。')
}

function saveWealth<T>(path: string, body: object, method: 'PATCH' | 'POST' = 'PATCH') {
  return request<T>(`/api/${path}`, '保存失败，请重试。', {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }, true)
}

export function saveCashFlow(month: string, changes: Partial<CashFlow>) {
  return saveWealth<CashFlow>('wealth-cash-flow', { month, ...changes })
}

export function saveReview(month: string, operation: ReviewOperation, balances: Record<number, number | null>) {
  return saveWealth('wealth-review', { month, operation, balances })
}

export function deleteWealthReview(month: string, stage: 'draft' | 'confirmed') {
  return request('/api/wealth-review', '删除失败，请重试。', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ month, operation: `delete-${stage}` }),
  }, true)
}

export function createWealthItem(name: string, kind: WealthItem['kind']) {
  return saveWealth<WealthItem>('wealth-items', { name, kind }, 'POST')
}

export function renameWealthItem(id: number, name: string) {
  return saveWealth<WealthItem>(`wealth-items/${id}`, { name })
}

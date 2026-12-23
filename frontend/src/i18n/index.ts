import { ref } from 'vue'
import zhCN from '@/locales/zh-CN'
import type { Messages } from '@/locales/zh-CN'
import { readStored, store } from '@/lib/storage'

export type Locale = 'zh-CN' | 'en'
export type LocalePreference = 'system' | Locale

type Paths<T> = { [K in keyof T & string]: T[K] extends string ? K : `${K}.${Paths<T[K]>}` }[keyof T & string]
export type MessageKey = Paths<Messages>

const localeKey = 'lifeos:locale'
// Chinese ships with the app; other languages load when they are chosen. Every language has every key: their type says so.
const loaders = { en: () => import('@/locales/en') }
let translateServer: ((message: string) => string | undefined) | undefined

const messages: Partial<Record<Locale, Messages>> = { 'zh-CN': zhCN }
export const locale = ref<Locale>('zh-CN')
export const localePreference = ref<LocalePreference>(readPreference())

/** Translates a message and fills in its {values}. Of "{n} day | {n} days", `n` picks the form. */
export function t(key: MessageKey, values: Record<string, unknown> = {}): string {
  const message = key.split('.').reduce<unknown>((group, name) => (group as Record<string, unknown>)[name], messages[locale.value]) as string
  const [one, other = one] = message.split(' | ')
  return (values.n === 1 ? one : other)!.replace(/\{(\w+)\}/g, (_, name: string) => String(values[name] ?? ''))
}

/** The reason the server gives is Chinese. In another language it is looked up, and `fallback` stands in for a new one. */
export function serverMessage(message: string, fallback: string) {
  return locale.value === 'zh-CN' ? message : translateServer?.(message) ?? fallback
}

function readPreference(): LocalePreference {
  const value = readStored(localeKey)
  return value === 'zh-CN' || value === 'en' ? value : 'system'
}

function systemLocale(): Locale {
  return navigator.languages.some((language) => /^zh\b/i.test(language)) ? 'zh-CN' : 'en'
}

async function apply() {
  const next = localePreference.value === 'system' ? systemLocale() : localePreference.value
  if (next !== 'zh-CN' && !messages[next]) {
    try {
      const language = await loaders[next]()
      messages[next] = language.default
      translateServer = language.translateServer
    } catch {
      return // Offline before the language was ever loaded: the page stays in the language it has.
    }
  }
  locale.value = next
  document.documentElement.lang = next
}

/** Shows the interface in another language at once; "system" follows the browser. Kept in this browser, like the theme. */
export function setLocale(preference: LocalePreference) {
  localePreference.value = preference
  store(localeKey, preference === 'system' ? null : preference)
  return apply()
}

export async function initLocale() {
  window.addEventListener('storage', (event) => {
    if (event.key !== localeKey && event.key !== null) return
    localePreference.value = readPreference()
    void apply()
  })
  window.addEventListener('languagechange', () => void apply())
  await apply()
}

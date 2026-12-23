import { computed, ref } from 'vue'
import { createI18n } from 'vue-i18n'
import zhCN from '@/locales/zh-CN'
import type { Messages } from '@/locales/zh-CN'
import { readStored, store } from '@/lib/storage'

export type Locale = 'zh-CN' | 'en'
export type LocalePreference = 'system' | Locale

type Paths<T> = { [K in keyof T & string]: T[K] extends string ? K : `${K}.${Paths<T[K]>}` }[keyof T & string]
export type MessageKey = Paths<Messages>

const localeKey = 'lifeos:locale'
// Chinese ships with the app and is the fallback; other languages load when they are chosen.
const loaders = { en: () => import('@/locales/en') }
let translateServer: ((message: string) => string | undefined) | undefined

const i18n = createI18n({
  legacy: false,
  locale: 'zh-CN',
  fallbackLocale: 'zh-CN',
  messages: { 'zh-CN': zhCN } as Record<string, Messages>,
})

export const localePreference = ref<LocalePreference>(readPreference())
export const locale = computed(() => i18n.global.locale.value as Locale)

/** Translates a message. `n` also picks the singular or plural form in languages that have one. */
export function t(key: MessageKey, values: Record<string, unknown> = {}): string {
  return typeof values.n === 'number' ? i18n.global.t(key, values, values.n) : i18n.global.t(key, values)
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
  if (next !== 'zh-CN' && !i18n.global.availableLocales.includes(next)) {
    try {
      const language = await loaders[next]()
      i18n.global.setLocaleMessage(next, language.default)
      translateServer = language.translateServer
    } catch {
      return // Offline before the language was ever loaded: the page stays in the language it has.
    }
  }
  i18n.global.locale.value = next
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

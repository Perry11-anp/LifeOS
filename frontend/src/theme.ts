import { computed, ref } from 'vue'
import { readStored, store } from './lib/storage'

export const themes = ['system', 'light', 'dark'] as const
export type ThemePreference = typeof themes[number]

// Accent presets; their colours live in styles/tokens.css under [data-accent]. Green is the default.
export const accents = ['green', 'teal', 'blue', 'purple', 'amber', 'graphite'] as const

export type Accent = typeof accents[number]

const themeKey = 'lifeos:theme'
const accentKey = 'lifeos:accent'
// Browser chrome (address bar, status bar) matches the canvas of each appearance.
const chromeColors = { light: '#f2f2f4', dark: '#111113' }
const darkSystem = window.matchMedia('(prefers-color-scheme: dark)')
const systemDark = ref(darkSystem.matches)

export const themePreference = ref<ThemePreference>(readTheme())
export const accent = ref<Accent>(readAccent())
export const resolvedTheme = computed(() =>
  themePreference.value === 'system' ? (systemDark.value ? 'dark' : 'light') : themePreference.value,
)

function readTheme(): ThemePreference {
  const value = readStored(themeKey)
  return value === 'light' || value === 'dark' ? value : 'system'
}

function readAccent(): Accent {
  const value = readStored(accentKey)
  return accents.find((option) => option === value) ?? 'green'
}

function apply() {
  const theme = resolvedTheme.value
  const root = document.documentElement
  root.dataset.theme = theme
  root.dataset.accent = accent.value
  for (const meta of document.querySelectorAll('meta[name="theme-color"]')) meta.setAttribute('content', chromeColors[theme])
}

// Both choices belong to this browser or desktop app, like the sidebar preference; "system" follows the device.
export function setThemePreference(preference: ThemePreference) {
  themePreference.value = preference
  store(themeKey, preference === 'system' ? null : preference)
  apply()
}

export function setAccent(value: Accent) {
  accent.value = value
  store(accentKey, value === 'green' ? null : value)
  apply()
}

export function initTheme() {
  apply()
  darkSystem.addEventListener('change', (event) => {
    systemDark.value = event.matches
    apply()
  })
  window.addEventListener('storage', (event) => {
    if (event.key !== themeKey && event.key !== accentKey && event.key !== null) return
    themePreference.value = readTheme()
    accent.value = readAccent()
    apply()
  })
}

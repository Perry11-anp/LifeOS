import { computed, ref } from 'vue'

export type ThemePreference = 'system' | 'light' | 'dark'

export const themeOptions = [
  { value: 'system', label: '跟随系统' },
  { value: 'light', label: '浅色' },
  { value: 'dark', label: '深色' },
] as const

// Accent presets; their colours live in styles.css under [data-accent]. Green is the default.
export const accentOptions = [
  { value: 'green', label: '墨绿' },
  { value: 'teal', label: '青碧' },
  { value: 'blue', label: '靛蓝' },
  { value: 'purple', label: '暮紫' },
  { value: 'amber', label: '琥珀' },
  { value: 'graphite', label: '石墨' },
] as const

export type Accent = typeof accentOptions[number]['value']

const themeKey = 'lifeos:theme'
const accentKey = 'lifeos:accent'
// Browser chrome (address bar, status bar) matches the canvas of each appearance.
const chromeColors = { light: '#f6f7f3', dark: '#111113' }
const darkSystem = window.matchMedia('(prefers-color-scheme: dark)')
const systemDark = ref(darkSystem.matches)

export const themePreference = ref<ThemePreference>(readTheme())
export const accent = ref<Accent>(readAccent())
export const resolvedTheme = computed(() =>
  themePreference.value === 'system' ? (systemDark.value ? 'dark' : 'light') : themePreference.value,
)

function read(key: string) {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

function readTheme(): ThemePreference {
  const value = read(themeKey)
  return value === 'light' || value === 'dark' ? value : 'system'
}

function readAccent(): Accent {
  const value = read(accentKey)
  return accentOptions.find((option) => option.value === value)?.value ?? 'green'
}

// A default choice is stored as no entry.
function store(key: string, value: string | null) {
  try {
    if (value === null) window.localStorage.removeItem(key)
    else window.localStorage.setItem(key, value)
  } catch {
    // The choice still applies to this visit when storage is unavailable.
  }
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

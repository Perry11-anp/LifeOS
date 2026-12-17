import { computed, ref } from 'vue'

export type ThemePreference = 'system' | 'light' | 'dark'

export const themeOptions = [
  { value: 'system', label: '跟随系统' },
  { value: 'light', label: '浅色' },
  { value: 'dark', label: '深色' },
] as const

const storageKey = 'lifeos:theme'
// Browser chrome (address bar, status bar) matches the canvas of each appearance.
const chromeColors = { light: '#ffffff', dark: '#191919' }
const darkSystem = window.matchMedia('(prefers-color-scheme: dark)')
const systemDark = ref(darkSystem.matches)

export const themePreference = ref<ThemePreference>(readPreference())
export const resolvedTheme = computed(() =>
  themePreference.value === 'system' ? (systemDark.value ? 'dark' : 'light') : themePreference.value,
)

function readPreference(): ThemePreference {
  try {
    const value = window.localStorage.getItem(storageKey)
    return value === 'light' || value === 'dark' ? value : 'system'
  } catch {
    return 'system'
  }
}

// Every color swaps in the same frame: transitions pause until the new theme has been drawn once.
function apply() {
  const theme = resolvedTheme.value
  const root = document.documentElement
  root.classList.add('theme-switching')
  root.dataset.theme = theme
  for (const meta of document.querySelectorAll('meta[name="theme-color"]')) meta.setAttribute('content', chromeColors[theme])
  void root.offsetHeight
  requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove('theme-switching')))
}

// The choice belongs to this browser or desktop app, like the sidebar preference; "system" follows the device.
export function setThemePreference(preference: ThemePreference) {
  themePreference.value = preference
  try {
    if (preference === 'system') window.localStorage.removeItem(storageKey)
    else window.localStorage.setItem(storageKey, preference)
  } catch {
    // The choice still applies to this visit when storage is unavailable.
  }
  apply()
}

export function initTheme() {
  apply()
  darkSystem.addEventListener('change', (event) => {
    systemDark.value = event.matches
    apply()
  })
  window.addEventListener('storage', (event) => {
    if (event.key !== storageKey && event.key !== null) return
    themePreference.value = readPreference()
    apply()
  })
}

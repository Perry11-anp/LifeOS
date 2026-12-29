import type { IconName } from './components/ui/icon'

// Every page once, in the order of the sidebar. Its name is also the key of its label: nav.<name>.
const pages = [
  { name: 'home', path: '/', icon: 'home' },
  { name: 'journal', path: '/journal', icon: 'journal' },
  { name: 'dreams', path: '/dreams', icon: 'sparkles' },
  { name: 'annual-plan', path: '/annual-plan', icon: 'target' },
  { name: 'career', path: '/career', icon: 'briefcase' },
  { name: 'health', path: '/health', icon: 'health' },
  { name: 'wealth', path: '/wealth', icon: 'wallet' },
  { name: 'practice', path: '/practice', icon: 'repeat' },
  { name: 'learning', path: '/learning', icon: 'book' },
  { name: 'hobbies', path: '/hobbies', icon: 'palette' },
  { name: 'moments', path: '/moments', icon: 'star' },
  { name: 'settings', path: '/settings', icon: 'settings' },
] as const satisfies readonly { name: string; path: string; icon: IconName }[]

export type PageName = typeof pages[number]['name']
export const navigation: readonly { name: PageName; path: string; icon: IconName }[] = pages
export const morePage = { name: 'more', path: '/more', icon: 'more' } as const

// The phone's tab bar holds the daily pages; the others are one tap away under 更多.
export const tabNames = ['home', 'annual-plan', 'health'] as const satisfies readonly PageName[]
export const moreNavigation = navigation.filter((page) => !(tabNames as readonly string[]).includes(page.name))
export const pageIcon = Object.fromEntries(pages.map(({ name, icon }) => [name, icon])) as Record<PageName, IconName>

import { nextTick, watch } from 'vue'
import type { WatchSource } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import type { IconName } from './components/ui/icon'
import type { MessageKey } from './i18n'

const createQuery = { create: '1' }

/** Offered by the + of the top bar and of the phone's tab bar. */
export const quickCreateActions = [
  { label: 'quickCreate.action', icon: 'check', name: 'home' },
  { label: 'quickCreate.journal', icon: 'journal', name: 'journal' },
  { label: 'quickCreate.annualGoal', icon: 'target', name: 'annual-plan' },
  { label: 'quickCreate.health', icon: 'health', name: 'health' },
  { label: 'quickCreate.moment', icon: 'star', name: 'moments' },
] as const satisfies readonly { label: MessageKey; icon: IconName; name: string }[]

type QuickCreatePage = (typeof quickCreateActions)[number]['name']

/** The way to a page with its new form open. On the page itself, what is being looked at stays. */
export function useQuickCreateLinks() {
  const route = useRoute()
  return (name: QuickCreatePage): RouteLocationRaw => ({ name, query: { ...(route.name === name && route.query), ...createQuery } })
}

/** Runs `open` when the page is entered through a quick-create link, once its data is there. */
export function useQuickCreate(name: QuickCreatePage, ready: WatchSource<boolean>, open: () => void | Promise<void>) {
  const route = useRoute()
  const router = useRouter()
  watch([() => route.name === name && route.query.create === createQuery.create, ready], async ([requested, available]) => {
    if (!requested || !available) return
    const destination = { name, query: { ...route.query, create: undefined } }
    const path = router.resolve(destination).fullPath
    if (await router.replace(destination) || route.fullPath !== path) return
    await nextTick()
    await open()
  }, { immediate: true, flush: 'post' })
}

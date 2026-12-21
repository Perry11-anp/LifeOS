import { nextTick, watch } from 'vue'
import type { Ref, WatchSource } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import type { IconName } from './icons'

const createQuery = { create: '1' }

export const quickCreateActions = [
  { label: '新增事项', icon: 'check', to: { name: 'home', query: createQuery } },
  { label: '新建年度目标', icon: 'target', to: { name: 'annual-plan', query: createQuery } },
  { label: '添加健康记录', icon: 'health', to: { name: 'health', query: createQuery } },
  { label: '记录重要时刻', icon: 'star', to: { name: 'moments', query: createQuery } },
] as const satisfies readonly { label: string; icon: IconName; to: RouteLocationRaw }[]

type QuickCreateRoute = (typeof quickCreateActions)[number]['to']['name']

export function useQuickCreate(
  name: QuickCreateRoute,
  ready: WatchSource<boolean>,
  open: () => void | Promise<void>,
  // Where an inline composer takes focus. Forms in a dialog focus their first field themselves.
  target?: Readonly<Ref<HTMLElement | null>>,
) {
  const route = useRoute()
  const router = useRouter()
  watch([() => route.name === name && route.query.create === createQuery.create, ready], async ([requested, available]) => {
    if (!requested || !available) return

    const destination = { name, query: { ...route.query, create: undefined } }
    const path = router.resolve(destination).fullPath
    if (await router.replace(destination) || route.fullPath !== path) return

    await open()
    await nextTick()
    if (route.fullPath !== path) return
    target?.value?.focus({ preventScroll: true })
    target?.value?.scrollIntoView({ block: 'start', behavior: 'instant' })
  }, { immediate: true, flush: 'post' })
}

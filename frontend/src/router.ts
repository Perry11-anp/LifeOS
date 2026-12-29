import { watchEffect } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { closeTopOverlay } from './composables/overlay'
import { clearDailyPlanOrigin, readDailyPlanOrigin } from './home-source'
import { t } from './i18n'
import type { MessageKey } from './i18n'
import { codeMissing, lazy } from './lazy'
import { morePage, navigation } from './navigation'
import HomeView from './views/HomeView.vue'
// Keep the route to the update panel available when a deployment replaces lazy chunks.
import MoreView from './views/MoreView.vue'
import SettingsView from './views/SettingsView.vue'

const lazyViews = {
  journal: lazy(() => import('./views/JournalView.vue')),
  dreams: lazy(() => import('./views/DreamsView.vue')),
  'annual-plan': lazy(() => import('./views/AnnualPlanView.vue')),
  career: lazy(() => import('./views/CareerView.vue')),
  health: lazy(() => import('./views/HealthView.vue')),
  wealth: lazy(() => import('./views/WealthView.vue')),
  practice: lazy(() => import('./views/PracticeView.vue')),
  learning: lazy(() => import('./views/LearningView.vue')),
  hobbies: lazy(() => import('./views/HobbiesView.vue')),
  moments: lazy(() => import('./views/MomentsView.vue')),
}
const views = { home: HomeView, ...lazyViews, settings: SettingsView } satisfies Record<string, RouteRecordRaw['component']>

declare module 'vue-router' {
  interface RouteMeta { title: MessageKey }
}

const history = createWebHashHistory()
// The browser's or the phone's back button, heard before the router acts on it.
let goingBack = false
history.listen((_to, _from, { delta }) => { goingBack = delta < 0 })

export const router = createRouter({
  history,
  routes: [
    ...navigation.map(({ name, path }) => ({ name, path, component: views[name], meta: { title: `nav.${name}` as const } })),
    { name: morePage.name, path: morePage.path, component: MoreView, meta: { title: 'nav.more' } },
    { path: '/:pathMatch(.*)*', redirect: { name: 'home' } },
  ],
  scrollBehavior: (to) => to.name === 'home' && readDailyPlanOrigin() ? false : { top: 0 },
})

router.onError((_error, to) => codeMissing(to.fullPath))

router.beforeEach((to, from) => {
  // Back first closes what is open above the page: a sheet, a dialog, a menu.
  const back = goingBack
  goingBack = false
  if (back && closeTopOverlay()) return false
  if (from.name === 'home' && window.history.state?.current === from.fullPath
    && readDailyPlanOrigin()?.destination !== to.fullPath) {
    clearDailyPlanOrigin()
  }
})

watchEffect(() => {
  const { title } = router.currentRoute.value.meta
  document.title = title ? `${t(title)} · LifeOS` : 'LifeOS'
})

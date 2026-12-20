import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { clearDailyPlanOrigin, readDailyPlanOrigin } from './home-source'
import { morePage, navigation } from './navigation'
import HomeView from './views/HomeView.vue'
import ModuleView from './views/ModuleView.vue'
// Keep the route to the update panel available when a deployment replaces lazy chunks.
import MoreView from './views/MoreView.vue'
import SettingsView from './views/SettingsView.vue'

const lazyViews = {
  dreams: () => import('./views/DreamsView.vue'),
  'annual-plan': () => import('./views/AnnualPlanView.vue'),
  career: () => import('./views/CareerView.vue'),
  health: () => import('./views/HealthView.vue'),
  wealth: () => import('./views/WealthView.vue'),
  practice: () => import('./views/PracticeView.vue'),
  learning: () => import('./views/LearningView.vue'),
  hobbies: () => import('./views/HobbiesView.vue'),
  moments: () => import('./views/MomentsView.vue'),
}
const views: Record<string, RouteRecordRaw['component']> = { home: HomeView, ...lazyViews, settings: SettingsView }

/** Loads the other pages' code once the browser is idle, so opening a page for the first time waits only for its data. */
export function preloadViews() {
  const load = () => {
    // A load error shows up when the page is opened, as it would without preloading.
    for (const view of Object.values(lazyViews)) void view().catch(() => undefined)
  }
  if ('requestIdleCallback' in window) window.requestIdleCallback(load, { timeout: 3000 })
  else setTimeout(load, 1000)
}

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    ...navigation.map(({ name, path, label }) => ({
      name,
      path,
      component: views[name] ?? ModuleView,
      meta: { label },
    })),
    {
      name: morePage.name,
      path: morePage.path,
      component: MoreView,
      meta: { label: morePage.label },
    },
    { path: '/:pathMatch(.*)*', redirect: { name: 'home' } },
  ],
  scrollBehavior: (to) => to.name === 'home' && readDailyPlanOrigin() ? false : { top: 0 },
})

router.beforeEach((to, from) => {
  if (from.name === 'home' && window.history.state?.current === from.fullPath
    && readDailyPlanOrigin()?.destination !== to.fullPath) {
    clearDailyPlanOrigin()
  }
})

router.afterEach((route) => {
  document.title = `${String(route.meta.label)} · LifeOS`
})

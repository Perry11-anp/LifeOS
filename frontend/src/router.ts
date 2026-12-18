import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { clearDailyPlanOrigin, readDailyPlanOrigin } from './home-source'
import { morePage, navigation } from './navigation'
import HomeView from './views/HomeView.vue'
import ModuleView from './views/ModuleView.vue'
// Keep the route to the update panel available when a deployment replaces lazy chunks.
import MoreView from './views/MoreView.vue'
import SettingsView from './views/SettingsView.vue'

const views: Record<string, RouteRecordRaw['component']> = {
  home: HomeView,
  'annual-plan': () => import('./views/AnnualPlanView.vue'),
  career: () => import('./views/CareerView.vue'),
  health: () => import('./views/HealthView.vue'),
  wealth: () => import('./views/WealthView.vue'),
  practice: () => import('./views/PracticeView.vue'),
  learning: () => import('./views/LearningView.vue'),
  hobbies: () => import('./views/HobbiesView.vue'),
  moments: () => import('./views/MomentsView.vue'),
  settings: SettingsView,
}

// Modules that are pages with a database; each record has its own page under the module (`/dreams/12`).
const pages: Record<string, RouteRecordRaw['component']> = {
  dreams: () => import('./modules/dreams/DreamsPage.vue'),
}

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    ...navigation.map(({ name, path, label }) => ({
      name,
      path: pages[name] ? `${path}/:id(\\d+|new)?` : path,
      component: pages[name] ?? views[name] ?? ModuleView,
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
  // Opening or closing a record beside its database keeps the page where it is.
  scrollBehavior: (to, from, saved) => {
    if ((to.path === from.path && to.query.peek !== from.query.peek) || (to.name === 'home' && readDailyPlanOrigin())) {
      return false
    }
    return saved ?? { top: 0 }
  },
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

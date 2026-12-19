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
  health: () => import('./views/HealthView.vue'),
  wealth: () => import('./views/WealthView.vue'),
  hobbies: () => import('./views/HobbiesView.vue'),
  moments: () => import('./views/MomentsView.vue'),
  settings: SettingsView,
}

// Modules that are pages with databases. Each record has its own page under the module (`/dreams/12`); records of
// a module's further databases are under their name (`/annual-plan/month-goals/5`).
const pages: Record<string, [RouteRecordRaw['component'], string?]> = {
  dreams: [() => import('./modules/dreams/DreamsPage.vue')],
  'annual-plan': [() => import('./modules/annual-plan/AnnualPlanPage.vue'), 'month-goals'],
  career: [() => import('./modules/career/CareerPage.vue'), 'career-contacts'],
  practice: [() => import('./modules/practice/PracticePage.vue')],
  learning: [() => import('./modules/learning/LearningPage.vue'), 'learning-resources'],
}

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    ...navigation.map(({ name, path, label }) => ({
      name,
      path: pages[name] ? `${path}${pages[name][1] ? `/:collection(${pages[name][1]})?` : ''}/:id(\\d+|new)?` : path,
      component: pages[name]?.[0] ?? views[name] ?? ModuleView,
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

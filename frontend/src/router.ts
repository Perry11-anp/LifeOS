import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { clearDailyPlanOrigin, readDailyPlanOrigin } from './home-source'
import type { IconName } from './icons'
import HomeView from './views/HomeView.vue'
import ModuleView from './views/ModuleView.vue'

export const navigation: { name: string; path: string; label: string; icon: IconName; mobileLabel?: string }[] = [
  { name: 'home', path: '/', label: '首页总览', icon: 'home', mobileLabel: '首页' },
  { name: 'dreams', path: '/dreams', label: '人生理想', icon: 'sparkles' },
  { name: 'annual-plan', path: '/annual-plan', label: '年度计划', icon: 'target', mobileLabel: '计划' },
  { name: 'career', path: '/career', label: '事业发展', icon: 'briefcase' },
  { name: 'health', path: '/health', label: '健康管理', icon: 'health', mobileLabel: '健康' },
  { name: 'wealth', path: '/wealth', label: '财富管理', icon: 'wallet' },
  { name: 'practice', path: '/practice', label: '刻意练习', icon: 'repeat' },
  { name: 'learning', path: '/learning', label: '终身学习', icon: 'book' },
  { name: 'hobbies', path: '/hobbies', label: '兴趣爱好', icon: 'palette' },
  { name: 'moments', path: '/moments', label: '重要时刻', icon: 'star' },
  { name: 'settings', path: '/settings', label: '数据与设置', icon: 'settings' },
]

export const morePage = { name: 'more', path: '/more', label: '更多', icon: 'more' } as const
export const mobileTabs = navigation.filter((page) => page.mobileLabel)
export const moreNavigation = navigation.filter((page) => !page.mobileLabel)

const views: Record<string, RouteRecordRaw['component']> = {
  home: HomeView,
  dreams: () => import('./views/DreamsView.vue'),
  'annual-plan': () => import('./views/AnnualPlanView.vue'),
  career: () => import('./views/CareerView.vue'),
  health: () => import('./views/HealthView.vue'),
  wealth: () => import('./views/WealthView.vue'),
  practice: () => import('./views/PracticeView.vue'),
  learning: () => import('./views/LearningView.vue'),
  hobbies: () => import('./views/HobbiesView.vue'),
  moments: () => import('./views/MomentsView.vue'),
  settings: () => import('./views/SettingsView.vue'),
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
      component: () => import('./views/MoreView.vue'),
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

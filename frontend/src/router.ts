import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { clearDailyPlanOrigin, readDailyPlanOrigin } from './home-source'
import HomeView from './views/HomeView.vue'
import ModuleView from './views/ModuleView.vue'

export const navigation = [
  { name: 'home', path: '/', label: '首页总览' },
  { name: 'dreams', path: '/dreams', label: '人生理想' },
  { name: 'annual-plan', path: '/annual-plan', label: '年度计划' },
  { name: 'career', path: '/career', label: '事业发展' },
  { name: 'health', path: '/health', label: '健康管理' },
  { name: 'wealth', path: '/wealth', label: '财富管理' },
  { name: 'practice', path: '/practice', label: '刻意练习' },
  { name: 'learning', path: '/learning', label: '终身学习' },
  { name: 'hobbies', path: '/hobbies', label: '兴趣爱好' },
  { name: 'moments', path: '/moments', label: '重要时刻' },
  { name: 'settings', path: '/settings', label: '数据与设置' },
]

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

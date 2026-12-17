import type { IconName } from './icons'

// Each module is a page with an emoji icon; settings is a tool, so it keeps a line icon.
export const navigation: {
  name: string
  path: string
  label: string
  icon: IconName
  emoji?: string
  mobileLabel?: string
}[] = [
  { name: 'home', path: '/', label: '首页总览', icon: 'home', emoji: '🏠', mobileLabel: '首页' },
  { name: 'dreams', path: '/dreams', label: '人生理想', icon: 'sparkles', emoji: '✨' },
  { name: 'annual-plan', path: '/annual-plan', label: '年度计划', icon: 'target', emoji: '🎯', mobileLabel: '计划' },
  { name: 'career', path: '/career', label: '事业发展', icon: 'briefcase', emoji: '💼' },
  { name: 'health', path: '/health', label: '健康管理', icon: 'health', emoji: '🏃', mobileLabel: '健康' },
  { name: 'wealth', path: '/wealth', label: '财富管理', icon: 'wallet', emoji: '💰' },
  { name: 'practice', path: '/practice', label: '刻意练习', icon: 'repeat', emoji: '🔁' },
  { name: 'learning', path: '/learning', label: '终身学习', icon: 'book', emoji: '📚' },
  { name: 'hobbies', path: '/hobbies', label: '兴趣爱好', icon: 'palette', emoji: '🎨' },
  { name: 'moments', path: '/moments', label: '重要时刻', icon: 'star', emoji: '🏆' },
  { name: 'settings', path: '/settings', label: '数据与设置', icon: 'settings' },
]

export const morePage = { name: 'more', path: '/more', label: '更多', icon: 'more' } as const
export const mobileTabs = navigation.filter((page) => page.mobileLabel)
export const moreNavigation = navigation.filter((page) => !page.mobileLabel)

import { ref } from 'vue'
import { request } from '../../api'
import type { Action } from '../../api'
import { defineCollection, named, renamed } from '../../collection/collection'
import type { Collection } from '../../collection/collection'
import { readPractice, saveRecord } from '../../planning'
import type { PracticeData, Skill } from '../../planning'
import SkillPractice from './SkillPractice.vue'

export type SkillRow = Skill & { title: string }

// Skills load together with every practice session, planned or done.
export const practice = ref<PracticeData>()

/** A skill's sessions: the planned ones by date, then the ones done, newest first. */
export function sessionsOf(skillId: number) {
  const sessions = practice.value?.actions.filter((action) => action.skillId === skillId) ?? []
  const done = (action: Action) => action.result?.practicedOn ?? ''
  return [
    ...sessions.filter((action) => !action.result).sort((first, second) => first.date.localeCompare(second.date)),
    ...sessions.filter((action) => action.result).sort((first, second) => done(second).localeCompare(done(first)) || second.id - first.id),
  ]
}

const latest = (skill: SkillRow, key: 'feedback' | 'nextStep') =>
  sessionsOf(skill.id).find(({ result }) => result?.[key])?.result?.[key] ?? ''

export const skills: Collection<SkillRow> = defineCollection<SkillRow>({
  name: 'skills',
  module: 'practice',
  label: '技能',
  noun: '技能',
  fields: [
    { key: 'title', label: '名称', type: 'text' },
    {
      key: 'sessions', label: '练习', type: 'progress', editor: SkillPractice, value: (skill) => {
        const sessions = sessionsOf(skill.id)
        return { completed: sessions.filter(({ result }) => result).length, total: sessions.length, unit: '次' }
      },
    },
    {
      key: 'minutes', label: '累计分钟', type: 'number',
      value: (skill) => sessionsOf(skill.id).reduce((total, { result }) => total + (result?.minutes ?? 0), 0),
    },
    { key: 'feedback', label: '上次反馈', type: 'longText', value: (skill) => latest(skill, 'feedback') },
    { key: 'nextStep', label: '下次改进点', type: 'longText', value: (skill) => latest(skill, 'nextStep') },
  ],
  views: ['table', 'gallery', 'list'],
  defaultView: { type: 'table', sort: null, hidden: [] },
  deleteDetails: '这个技能的全部练习安排和结果也会删除，相关每日计划会同步移除这些练习。',
  async load() {
    practice.value = await readPractice()
    return practice.value.skills.map(named)
  },
  create: async (title) => named(await saveRecord<Skill>('/api/skills', { name: title })),
  update: async (id, change) => named(await saveRecord<Skill>('/api/skills', renamed(change), id)),
  remove: (id) => request(`/api/skills/${id}`, '删除失败，请重试。', { method: 'DELETE' }, true),
})

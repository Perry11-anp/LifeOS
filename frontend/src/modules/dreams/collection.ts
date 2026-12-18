import { request } from '../../api'
import { defineCollection } from '../../collection/collection'
import type { Progress } from '../../collection/collection'
import { readPlanning, saveRecord } from '../../planning'
import type { Dream } from '../../planning'
import DreamGoals from './DreamGoals.vue'
import { goals, goalsOf } from './goals'

export const dreams = defineCollection<Dream>({
  name: 'dreams',
  module: 'dreams',
  label: '理想清单',
  noun: '理想',
  fields: [
    { key: 'title', label: '名称', type: 'text' },
    { key: 'targetDate', label: '目标日期', type: 'date' },
    {
      key: 'goals', label: '年度目标', type: 'progress', editor: DreamGoals,
      value: (dream): Progress | null => {
        const linked = goalsOf(dream.id)
        const completed = linked.filter((goal) => goal.completed).length
        return linked.length ? { completed, total: linked.length, unit: '项目标' } : null
      },
    },
    {
      key: 'stage', label: '阶段', type: 'select',
      value: (dream) => goalsOf(dream.id).length ? 'linked' : 'waiting',
      options: [
        { value: 'waiting', label: '待关联年度目标', color: 'gray' },
        { value: 'linked', label: '已有年度目标', color: 'blue' },
      ],
    },
    { key: 'reason', label: '为什么重要', type: 'longText' },
    { key: 'criteria', label: '实现标准', type: 'longText' },
  ],
  views: ['gallery', 'table', 'board', 'list'],
  defaultView: { type: 'gallery', sort: null, hidden: ['stage', 'reason', 'criteria'] },
  group: 'stage',
  deleteDetails: '关联的年度目标会保留，并解除与此理想的关联。',
  async load() {
    const data = await readPlanning()
    goals.value = data.annualChoices
    return data.dreams
  },
  create: (title) => saveRecord<Dream>('/api/dreams', { title }),
  update: (id, change) => saveRecord<Dream>('/api/dreams', change, id),
  async remove(id) {
    await request(`/api/dreams/${id}`, '删除失败，请重试。', { method: 'DELETE' }, true)
    for (const goal of goalsOf(id)) goal.dreamId = null
  },
})

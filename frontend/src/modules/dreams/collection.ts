import { request } from '../../api'
import { defineCollection, useCollection } from '../../collection/collection'
import type { Collection, Progress } from '../../collection/collection'
import { linkAnnualGoal, readPlanning, saveRecord } from '../../planning'
import type { Dream } from '../../planning'
import { goals, goalsOf } from './goals'

export const dreams: Collection<Dream> = defineCollection<Dream>({
  name: 'dreams',
  module: 'dreams',
  label: '理想清单',
  noun: '理想',
  fields: [
    { key: 'title', label: '名称', type: 'text' },
    { key: 'targetDate', label: '目标日期', type: 'date' },
    {
      key: 'goals', label: '目标进度', type: 'progress',
      value: (dream): Progress | null => {
        const linked = goalsOf(dream.id)
        const completed = linked.filter((goal) => goal.completed).length
        return linked.length ? { completed, total: linked.length, unit: '项目标' } : null
      },
    },
    {
      key: 'goalLinks', label: '年度目标', type: 'links',
      value: (dream) => goalsOf(dream.id).map((goal) => ({
        value: goal.id, label: goal.title, detail: `${goal.year} 年 · ${goal.completed ? '已完成' : '进行中'}`,
        to: { name: 'annual-plan', params: { id: goal.id }, query: { year: goal.year } },
      })),
      choices: (dream) => goals.value.filter((goal) => goal.dreamId !== dream.id).map((goal) => {
        const owner = useCollection(dreams).rows.value.find((item) => item.id === goal.dreamId)
        return { value: goal.id, label: `${goal.year} 年 · ${goal.title}${owner ? `（当前关联 ${owner.title}）` : ''}` }
      }),
      async link(id, dream) {
        const saved = await linkAnnualGoal(Number(id), dream?.id ?? null)
        goals.value.find((goal) => goal.id === saved.id)!.dreamId = saved.dreamId
      },
      add: (dream) => ({ label: '为此理想新建年度目标', to: { name: 'annual-plan', params: { id: 'new' }, query: { dream: dream.id } } }),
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
  defaultView: { type: 'gallery', sort: null, hidden: ['goalLinks', 'stage', 'reason', 'criteria'] },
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

import { ref } from 'vue'
import { request } from '../../api'
import type { Action } from '../../api'
import { defineCollection, named, recordRoute, renamed, sharedRequest, useCollection } from '../../collection/collection'
import type { Collection, Progress } from '../../collection/collection'
import SourceActions from '../../components/SourceActions.vue'
import type { SourceRow } from '../../components/SourceActions.vue'
import { readLearning } from '../../library'
import type { Collection as Direction, LearningResource } from '../../library'
import { saveRecord } from '../../planning'
import { router } from '../../router'

type DirectionRow = Direction & { title: string }
type ResourceRow = LearningResource & SourceRow

// Directions, their resources and the resources' daily actions load together.
const learning = ref<Awaited<ReturnType<typeof readLearning>>>()
const readShared = sharedRequest(readLearning)

async function read() {
  learning.value = await readShared()
  return learning.value
}

const states = [
  { value: 'planned', label: '想学', color: 'gray' },
  { value: 'active', label: '在学', color: 'blue' },
  { value: 'completed', label: '已学完', color: 'green' },
] as const
const resourcesOf = (directionId: number) => learning.value?.resources.filter((item) => item.directionId === directionId) ?? []

// A resource carries its actions and today's date for the actions editor.
function resourceRow(resource: LearningResource): ResourceRow {
  const actions = learning.value?.actions.filter((action) => action.resourceId === resource.id) ?? []
  return { ...named(resource), actions, today: learning.value?.today ?? '' }
}

// Directions show their resources, so a change to a resource reads the module again.
async function save(change: object, id?: number) {
  const saved = await saveRecord<LearningResource>('/api/learning-resources', change, id)
  await read()
  return resourceRow(saved)
}

async function remove(path: string, id: number) {
  await request(`/api/${path}/${id}`, '删除失败，请重试。', { method: 'DELETE' }, true)
  await read()
}

export const directions: Collection<DirectionRow> = defineCollection<DirectionRow>({
  name: 'learning-directions',
  module: 'learning',
  label: '学习方向',
  noun: '学习方向',
  fields: [
    { key: 'title', label: '名称', type: 'text' },
    {
      key: 'progress', label: '学习', type: 'progress', value: (direction): Progress => {
        const items = resourcesOf(direction.id)
        return { completed: items.filter(({ status }) => status === 'completed').length, total: items.length, unit: '份资料' }
      },
    },
    {
      key: 'resources', label: '学习资料', type: 'links',
      value: (direction) => resourcesOf(direction.id).map((item) => ({ value: item.id, label: item.name, to: recordRoute(resources, item.id) })),
      add: (direction) => ({ label: '添加资料', to: recordRoute(resources, 'new', { direction: String(direction.id) }) }),
    },
    { key: 'description', label: '方向说明', type: 'longText' },
  ],
  views: ['gallery', 'table', 'list'],
  defaultView: { type: 'gallery', sort: null, hidden: [] },
  deleteDetails: '此方向下的学习资料也会删除。已安排的学习行动会保留在首页的对应日期，归为临时事项。',
  load: async () => (await read()).directions.map(named),
  create: async (title) => named(await saveRecord<Direction>('/api/learning-directions', { name: title })),
  update: async (id, change) => named(await saveRecord<Direction>('/api/learning-directions', renamed(change), id)),
  async remove(id) {
    await remove('learning-directions', id)
    await useCollection(resources).load()
  },
})

export const resources: Collection<ResourceRow> = defineCollection<ResourceRow>({
  name: 'learning-resources',
  module: 'learning',
  path: 'learning-resources',
  label: '学习资料',
  noun: '学习资料',
  fields: [
    { key: 'title', label: '名称', type: 'text' },
    { key: 'status', label: '学习状态', type: 'select', options: [...states] },
    {
      key: 'directionId', label: '学习方向', type: 'select',
      choices: () => learning.value?.directions.map((item) => ({ value: item.id, label: item.name, to: { name: 'learning', params: { id: item.id } } })) ?? [],
    },
    {
      key: 'kind', label: '资料类型', type: 'select', options: [
        { value: 'book', label: '书籍', color: 'brown' }, { value: 'course', label: '课程', color: 'purple' },
        { value: 'other', label: '其他资料', color: 'gray' },
      ],
    },
    {
      key: 'actions', label: '行动', type: 'progress', editor: SourceActions,
      value: ({ actions }: { actions: Action[] }) => ({ completed: actions.filter(({ completed }) => completed).length, total: actions.length, unit: '项行动' }),
    },
    { key: 'notes', label: '学习笔记', type: 'longText' },
    { key: 'application', label: '应用与成果', type: 'longText' },
  ],
  views: ['board', 'table', 'gallery', 'list'],
  defaultView: { type: 'board', sort: null, hidden: ['notes', 'application'] },
  group: 'status',
  deleteDetails: '已安排的学习行动会保留在首页的对应日期，归为临时事项。',
  load: async () => (await read()).resources.map(resourceRow),
  async create(title) {
    const directionId = Number(router.currentRoute.value.query.direction) || (learning.value ?? await read()).directions[0]?.id
    if (!directionId) throw new Error('请先新建学习方向。')
    return save({ name: title, directionId, kind: 'book', status: 'planned' })
  },
  update: (id, change) => save(renamed(change), id),
  remove: (id) => remove('learning-resources', id),
})

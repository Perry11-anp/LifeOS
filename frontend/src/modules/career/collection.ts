import { ref } from 'vue'
import { request } from '../../api'
import { defineCollection, named, renamed, sharedRequest } from '../../collection/collection'
import type { Collection, Progress } from '../../collection/collection'
import { readCareer } from '../../career'
import type { Contact, Project } from '../../career'
import { saveRecord } from '../../planning'
import ContactLog from './ContactLog.vue'
import ProjectTasks from './ProjectTasks.vue'

export type ProjectRow = Project & { title: string }
export type ContactRow = Contact & { title: string }

// Projects and contacts load together with their to-dos, daily actions and conversations.
export const career = ref<Awaited<ReturnType<typeof readCareer>>>()
const readShared = sharedRequest(readCareer)

async function readCareerData() {
  career.value = await readShared()
  return career.value
}

export const todosOf = (projectId: number) => career.value?.todos.filter((todo) => todo.projectId === projectId) ?? []
export const actionsOf = (kind: 'project' | 'contact', id: number) => career.value?.actions.filter((action) =>
  action.kind === kind && (action.kind === 'project' ? action.projectId : action.contactId) === id) ?? []
export const talksOf = (contactId: number) => career.value?.communications.filter((talk) => talk.contactId === contactId) ?? []

const count = (items: { completed: boolean }[], unit: string): Progress => ({
  completed: items.filter((item) => item.completed).length, total: items.length, unit,
})

// Saving a next step or a follow-up date schedules its daily action, so the actions are read again.
async function save<R extends { name: string }>(path: string, change: object, id?: number) {
  const saved = named(await saveRecord<R>(path, change, id))
  await readCareerData()
  return saved
}

async function remove(path: string, id: number) {
  await request(`/api/${path}/${id}`, '删除失败，请重试。', { method: 'DELETE' }, true)
  await readCareerData()
}

export const projects: Collection<ProjectRow> = defineCollection<ProjectRow>({
  name: 'career-projects',
  module: 'career',
  label: '项目',
  noun: '项目',
  fields: [
    { key: 'title', label: '名称', type: 'text' },
    {
      key: 'status', label: '阶段', type: 'select', options: [
        { value: 'planned', label: '待开始', color: 'gray' },
        { value: 'active', label: '进行中', color: 'blue' },
        { value: 'completed', label: '已完成', color: 'green' },
      ],
    },
    {
      key: 'tasks', label: '任务', type: 'progress', editor: ProjectTasks,
      value: (project) => count([...todosOf(project.id), ...actionsOf('project', project.id)], '项任务'),
    },
    { key: 'deadline', label: '截止日期', type: 'date' },
    { key: 'delivery', label: '交付成果', type: 'longText' },
    { key: 'nextStep', label: '下一步', type: 'text' },
    { key: 'actionDate', label: '下一步日期', type: 'date' },
  ],
  views: ['board', 'table', 'gallery', 'list'],
  defaultView: { type: 'board', sort: null, hidden: ['nextStep', 'actionDate'] },
  group: 'status',
  deleteDetails: '项目中的 To Do 也会删除。已安排的下一步会保留在首页的对应日期，归为临时事项。',
  load: async () => (await readCareerData()).projects.map(named),
  create: (title) => save<Project>('/api/career-projects', { name: title }),
  update: (id, change) => save<Project>('/api/career-projects', renamed(change), id),
  remove: (id) => remove('career-projects', id),
})

export const contacts: Collection<ContactRow> = defineCollection<ContactRow>({
  name: 'career-contacts',
  module: 'career',
  path: 'career-contacts',
  label: '人脉',
  noun: '联系人',
  fields: [
    { key: 'title', label: '姓名', type: 'text' },
    { key: 'nextDate', label: '下次跟进', type: 'date' },
    { key: 'frequency', label: '联系频率（天）', type: 'number' },
    { key: 'followUps', label: '跟进', type: 'progress', value: (contact) => count(actionsOf('contact', contact.id), '项跟进') },
    { key: 'background', label: '认识背景', type: 'longText' },
    { key: 'talks', label: '沟通记录', type: 'date', value: (contact) => talksOf(contact.id)[0]?.date ?? null, editor: ContactLog },
  ],
  views: ['table', 'list', 'gallery'],
  defaultView: { type: 'table', sort: null, hidden: ['background'] },
  deleteDetails: '此联系人的沟通历史也会删除。已安排的跟进会保留在首页的对应日期，归为临时事项。',
  load: async () => (await readCareerData()).contacts.map(named),
  create: (title) => save<Contact>('/api/career-contacts', { name: title }),
  update: (id, change) => save<Contact>('/api/career-contacts', renamed(change), id),
  remove: (id) => remove('career-contacts', id),
})

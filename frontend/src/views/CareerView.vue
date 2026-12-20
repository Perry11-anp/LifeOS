<script setup lang="ts">
import { computed, onMounted, ref, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { updateAction } from '../api'
import AddButton from '../components/AddButton.vue'
import AppIcon from '../components/AppIcon.vue'
import DeleteRecordButton from '../components/DeleteRecordButton.vue'
import MoveRecordForm from '../components/MoveRecordForm.vue'
import ActionLinkPicker from '../components/ActionLinkPicker.vue'
import RowActions from '../components/RowActions.vue'
import TaskProgress from '../components/TaskProgress.vue'
import {
  createProjectTodo, moveCommunication, projectStages, readCareer, saveCommunication, saveContact, saveProject,
  setProjectTodoCompleted, updateProjectTodo,
} from '../career'
import type { Communication, Contact, Project, ProjectAction, ProjectTodo } from '../career'
import { focusInitialDashboardRecord } from '../home-source'

const route = useRoute()
const router = useRouter()
const data = ref<Awaited<ReturnType<typeof readCareer>>>()
const loadError = ref('')
const saving = ref(false)
const error = ref('')
const selectedProjectHeading = useTemplateRef<HTMLElement>('selected-project')
const selectedContactHeading = useTemplateRef<HTMLElement>('selected-contact')
focusInitialDashboardRecord(() => selectedProjectHeading.value ?? selectedContactHeading.value)

const projectCards = computed(() => {
  const cards = (data.value?.projects ?? []).map((project) => ({
    ...project, todos: [] as ProjectTodo[], actions: [] as ProjectAction[],
  }))
  const byId = new Map(cards.map((project) => [project.id, project]))
  for (const todo of data.value?.todos ?? []) byId.get(todo.projectId)?.todos.push(todo)
  for (const action of data.value?.actions ?? []) {
    if (action.kind === 'project') byId.get(action.projectId)?.actions.push(action)
  }
  return cards.map((project) => {
    const completedTodos = project.todos.filter((todo) => todo.completed).length
    const completedActions = project.actions.filter((action) => action.completed).length
    return {
      ...project, completedTodos, completedActions, completedTasks: completedTodos + completedActions,
      totalTasks: project.todos.length + project.actions.length,
    }
  })
})
const projects = computed(() => projectStages.map((stage) => ({
  ...stage, projects: projectCards.value.filter((project) => project.status === stage.id),
})))
const completedProjects = computed(() => projectCards.value.filter((project) => project.status === 'completed').length)
const selectedProject = computed(() => projectCards.value.find((item) => String(item.id) === route.query.project))
const otherProjectActions = computed(() => selectedProject.value?.actions.filter(
  (action) => action.id !== selectedProject.value?.actionId,
).reverse() ?? [])
const todoTitle = ref('')
const todoProjectId = ref<number>()
const editingTodoId = ref<number>()
const otherTodos = computed(() => data.value?.todos.filter((item) => item.projectId !== selectedProject.value?.id)
  .map((item) => ({ id: item.id, label: `${item.title} · ${data.value?.projects.find(({ id }) => id === item.projectId)?.name ?? ''}` })) ?? [])
const selectedContact = computed(() => data.value?.contacts.find((item) => String(item.id) === route.query.contact))
const followUps = computed(() => (data.value?.actions ?? []).filter(
  (action) => action.kind === 'contact' && action.contactId === selectedContact.value?.id,
))
const completedFollowUps = computed(() => followUps.value.filter((action) => action.completed).length)
const communications = computed(() => data.value?.communications.filter(
  (item) => item.contactId === selectedContact.value?.id,
) ?? [])
const otherCommunications = computed(() => data.value?.communications
  .filter((item) => item.contactId !== selectedContact.value?.id && item.actionId === null)
  .map((item) => ({
    id: item.id,
    label: `${item.date} · ${data.value?.contacts.find(({ id }) => id === item.contactId)?.name ?? ''} · ${item.notes.slice(0, 45)}`,
  })) ?? [])

const projectForm = ref<Pick<Project, 'name' | 'status' | 'delivery' | 'deadline' | 'nextStep' | 'actionDate'>>()
const contactForm = ref<Omit<Contact, 'id' | 'actionId'>>()
const communicationForm = ref<{ id?: number; contactId: number; date: string; notes: string; nextDate: string; actionId?: number; linked: boolean }>()
const communicationContact = computed(() => data.value?.contacts.find((item) => item.id === communicationForm.value?.contactId))

function editProject(project?: Project) {
  projectForm.value = {
    name: project?.name ?? '', status: project?.status ?? 'planned', delivery: project?.delivery ?? '',
    deadline: project?.deadline ?? '', nextStep: project?.nextStep ?? '', actionDate: project?.actionDate ?? '',
  }
  error.value = ''
}

function editContact(contact?: Contact) {
  contactForm.value = {
    name: contact?.name ?? '', background: contact?.background ?? '',
    frequency: contact?.frequency ?? null, nextDate: contact?.nextDate ?? '',
  }
  error.value = ''
}

function editCommunication(record?: Communication) {
  const today = data.value?.today ?? ''
  const contact = selectedContact.value
  if (!contact) return
  let actionId: number | undefined
  if (typeof route.query.action === 'string' && /^[1-9][0-9]*$/.test(route.query.action)) {
    actionId = Number(route.query.action)
  } else if (contact?.actionId && contact.nextDate && contact.nextDate <= today) {
    actionId = contact.actionId
  }
  communicationForm.value = {
    id: record?.id, contactId: contact.id, date: record?.date ?? today, notes: record?.notes ?? '',
    nextDate: '', actionId: record ? undefined : actionId, linked: Boolean(record?.actionId),
  }
  error.value = ''
}

function useFrequency() {
  const frequency = communicationContact.value?.frequency
  const form = communicationForm.value
  if (!frequency || !form?.date) return
  const date = new Date(`${form.date}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + frequency)
  form.nextDate = date.toISOString().split('T')[0] ?? ''
}

async function load() {
  loadError.value = ''
  const reading = readCareer()
  // Reopening the page shows what it showed before at once; the latest replaces it when it arrives.
  data.value ??= reading.last
  try {
    data.value = await reading
  } catch (cause) {
    loadError.value = (cause as Error).message
  }
}

async function submit(operation: () => Promise<void>) {
  if (saving.value) return
  saving.value = true
  error.value = ''
  try {
    await operation()
    await load()
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    saving.value = false
  }
}

function submitProject() {
  const form = projectForm.value
  if (!form) return
  void submit(async () => {
    const project = await saveProject({
      ...form, deadline: form.deadline || null, actionDate: form.actionDate || null,
    }, selectedProject.value?.id)
    await router.replace({ name: 'career', query: { project: project.id } })
    projectForm.value = undefined
  })
}

function submitContact() {
  const form = contactForm.value
  if (!form) return
  void submit(async () => {
    const contact = await saveContact({
      ...form, frequency: Number(form.frequency) || null, nextDate: form.nextDate || null,
    }, selectedContact.value?.id)
    await router.replace({ name: 'career', query: { contact: contact.id } })
    contactForm.value = undefined
  })
}

function submitCommunication() {
  const form = communicationForm.value
  const contact = communicationContact.value
  if (!form || !contact) return
  void submit(async () => {
    const values = { date: form.date, notes: form.notes, contactId: contact.id }
    if (form.id) await saveCommunication(values, form.id)
    else {
      await saveCommunication({ ...values, actionId: form.actionId, nextDate: form.nextDate || undefined })
    }
    await router.replace({ name: 'career', query: { contact: contact.id } })
    communicationForm.value = undefined
  })
}

function moveCommunicationToContact(id: number) {
  const contactId = selectedContact.value?.id
  if (!contactId) return
  void submit(async () => { await moveCommunication(id, contactId) })
}

function resetTodoForm(projectId = selectedProject.value?.id) {
  todoTitle.value = ''
  todoProjectId.value = projectId
  editingTodoId.value = undefined
}

function editTodo(todo: ProjectTodo) {
  editingTodoId.value = todo.id
  todoTitle.value = todo.title
  todoProjectId.value = todo.projectId
  error.value = ''
}

function submitTodo() {
  const projectId = todoProjectId.value
  const title = todoTitle.value.trim()
  const id = editingTodoId.value
  if (!projectId || !title) return
  void submit(async () => {
    if (id === undefined) await createProjectTodo(projectId, title)
    else await updateProjectTodo(id, { projectId, title })
    resetTodoForm()
    if (projectId !== selectedProject.value?.id) await router.replace({ name: 'career', query: { project: projectId } })
  })
}

function moveTodoToProject(id: number) {
  const projectId = selectedProject.value?.id
  if (!projectId) return
  void submit(async () => { await updateProjectTodo(id, { projectId }) })
}

async function careerRecordDeleted(kind: 'project' | 'contact', id: number) {
  if (String(id) === route.query[kind]) await router.replace({ name: 'career' })
  await load()
}

function todoDeleted(id: number) {
  if (editingTodoId.value === id) resetTodoForm()
  void load()
}

function communicationDeleted(id: number) {
  if (communicationForm.value?.id === id) communicationForm.value = undefined
  void load()
}

function toggleTodo(todo: ProjectTodo) {
  void submit(async () => { await setProjectTodoCompleted(todo.id, !todo.completed) })
}

watch(() => selectedProject.value?.id, (id) => resetTodoForm(id))

function toggleProjectAction(project: Project) {
  const actionId = project.actionId
  if (actionId) void submit(async () => { await updateAction(actionId, { completed: !project.actionCompleted }) })
}

function startProject() {
  if (route.query.new === 'project') editProject()
  else void router.push({ name: 'career', query: { new: 'project' } })
}

function startContact() {
  if (route.query.new === 'contact') editContact()
  else void router.push({ name: 'career', query: { new: 'contact' } })
}

watch(() => route.query, (query) => {
  projectForm.value = undefined
  contactForm.value = undefined
  communicationForm.value = undefined
  error.value = ''
  if (query.new === 'project') editProject()
  if (query.new === 'contact') editContact()
})
onMounted(() => {
  void load()
  if (route.query.new === 'project') editProject()
  if (route.query.new === 'contact') editContact()
})
</script>

<template>
  <header class="page-header"><h1>事业发展</h1></header>
  <div v-if="loadError" class="load-error">
    <p class="error-message" role="alert">{{ loadError }}</p>
    <button class="secondary-button" type="button" @click="load">重新加载</button>
  </div>
  <p v-else-if="!data" class="loading" role="status">正在读取事业记录…</p>
  <div v-if="data" class="planning-view">
    <section class="panel planning-panel" aria-labelledby="project-board">
      <div class="planning-header">
        <h2 id="project-board">项目看板</h2>
        <AddButton label="新建项目" @click="startProject" />
      </div>
      <TaskProgress
        class="career-progress" label="项目阶段完成进度" :completed="completedProjects"
        :total="projectCards.length" unit="个项目" empty="暂无项目"
      />
      <div class="career-board">
        <section v-for="stage in projects" :key="stage.id" class="career-column" :aria-label="stage.label">
          <h3>{{ stage.label }}</h3>
          <ul v-if="stage.projects.length">
            <li v-for="project in stage.projects" :key="project.id">
              <RouterLink
                :to="{ name: 'career', query: { project: project.id } }"
                :aria-current="project.id === selectedProject?.id ? 'true' : undefined"
                class="career-card"
              >
                <strong>{{ project.name }}</strong>
                <span v-if="project.delivery">{{ project.delivery }}</span>
                <time v-if="project.deadline" :datetime="project.deadline">截止 {{ project.deadline }}</time>
                <AppIcon name="chevronRight" class="career-card-arrow" />
              </RouterLink>
              <TaskProgress
                class="career-progress" :label="project.name + '的任务进度'" :completed="project.completedTasks"
                :total="project.totalTasks" unit="项任务" empty="暂无 To Do 或每日行动"
              />
            </li>
          </ul>
          <p v-else class="planning-empty">暂无项目</p>
        </section>
      </div>

      <section v-if="selectedProject && !projectForm" class="planning-subsection" aria-labelledby="selected-project">
        <div class="planning-header">
          <h3 id="selected-project" ref="selected-project" tabindex="-1">{{ selectedProject.name }}</h3>
          <div class="planning-actions">
            <button class="secondary-button" type="button" @click="editProject(selectedProject)">编辑项目</button>
            <DeleteRecordButton
              :key="selectedProject.id" resource="career-projects" :id="selectedProject.id" label="删除项目" :name="selectedProject.name" :disabled="saving"
              details="项目中的 To Do 也会删除。已安排的下一步会保留在首页的对应日期，归为临时事项。"
              @deleted="careerRecordDeleted('project', selectedProject.id)"
            />
          </div>
        </div>
        <TaskProgress
          class="career-progress" label="项目任务进度" :completed="selectedProject.completedTasks"
          :total="selectedProject.totalTasks" unit="项任务" empty="暂无 To Do 或每日行动"
        />
        <p v-if="selectedProject.totalTasks" class="planning-meta">
          To Do {{ selectedProject.completedTodos }} / {{ selectedProject.todos.length }} ·
          每日行动 {{ selectedProject.completedActions }} / {{ selectedProject.actions.length }}
        </p>
        <dl class="planning-facts">
          <dt>交付成果</dt><dd>{{ selectedProject.delivery || '待填写' }}</dd>
          <dt>截止日期</dt><dd>{{ selectedProject.deadline || '待定' }}</dd>
          <dt>下一步</dt><dd>{{ selectedProject.nextStep || '待填写' }}</dd>
          <template v-if="selectedProject.actionDate">
            <dt>执行日期</dt><dd>{{ selectedProject.actionDate }} · {{ selectedProject.actionCompleted ? '已完成' : '待完成' }}</dd>
          </template>
        </dl>
        <div v-if="selectedProject.actionId" class="planning-controls">
          <button class="secondary-button" type="button" :disabled="saving" @click="toggleProjectAction(selectedProject)">
            {{ selectedProject.actionCompleted ? '恢复为待完成' : '完成这一步' }}
          </button>
        </div>
        <ActionLinkPicker
          :key="selectedProject.id"
          :source="{ kind: 'project', sourceId: selectedProject.id }"
          :linked-action-id="selectedProject.actionId"
          :allow-link="!selectedProject.actionId || selectedProject.actionCompleted"
          :disabled="saving"
          @updated="load"
        />
        <section v-if="otherProjectActions.length" class="planning-subsection" aria-label="其他每日行动">
          <h4>其他每日行动</h4>
          <ul class="planning-action-list">
            <li v-for="action in otherProjectActions" :key="action.id">
              {{ action.title }}
              <p class="planning-meta"><time :datetime="action.date">{{ action.date }}</time> · {{ action.completed ? '已完成' : '待完成' }}</p>
            </li>
          </ul>
        </section>
        <section class="planning-subsection" aria-label="项目 To Do">
          <h4>项目 To Do</h4>
          <p>已完成 {{ selectedProject.completedTodos }} / {{ selectedProject.todos.length }} 项</p>
          <ul v-if="selectedProject.todos.length">
            <li v-for="todo in selectedProject.todos" :key="todo.id" class="career-todo hover-row">
              <label>
                <input
                  type="checkbox"
                  :checked="todo.completed"
                  :disabled="saving"
                  @click.prevent="toggleTodo(todo)"
                />
                {{ todo.title }}
              </label>
              <RowActions label="To Do 操作">
                <button
                  class="icon-button" type="button" :disabled="saving" :aria-label="'编辑 To Do：' + todo.title" data-tooltip="编辑 To Do"
                  @click="editTodo(todo)"
                ><AppIcon name="edit" /></button>
                <DeleteRecordButton
                  resource="career-todos" :id="todo.id" label="删除 To Do" :name="todo.title" :disabled="saving" @deleted="todoDeleted(todo.id)"
                />
              </RowActions>
            </li>
          </ul>
          <form class="planning-form" @submit.prevent="submitTodo">
            <label>To Do 名称<input v-model="todoTitle" maxlength="200" :readonly="saving" required /></label>
            <label>To Do 所属项目
              <select v-model="todoProjectId" :disabled="saving" required>
                <option v-for="item in data.projects" :key="item.id" :value="item.id">{{ item.name }}</option>
              </select>
            </label>
            <div class="planning-actions">
              <button class="secondary-button" type="submit" :disabled="saving || !todoTitle.trim()">{{ editingTodoId ? '保存 To Do' : '添加 To Do' }}</button>
              <button v-if="editingTodoId" class="secondary-button" type="button" :disabled="saving" @click="resetTodoForm()">取消</button>
            </div>
          </form>
          <MoveRecordForm
            v-if="!editingTodoId" :key="selectedProject.id" label="其他项目的 To Do" button="移入现有 To Do"
            :choices="otherTodos" :saving="saving" @move="moveTodoToProject"
          />
        </section>
      </section>

      <form v-if="projectForm" class="planning-form planning-subsection" aria-label="项目资料" @submit.prevent="submitProject">
        <label>项目名称<input v-model="projectForm.name" maxlength="200" required /></label>
        <label>项目阶段
          <select v-model="projectForm.status">
            <option v-for="stage in projectStages" :key="stage.id" :value="stage.id">{{ stage.label }}</option>
          </select>
        </label>
        <label class="planning-wide">交付成果<textarea v-model="projectForm.delivery" rows="2" maxlength="2000" /></label>
        <label>截止日期<input v-model="projectForm.deadline" type="date" /></label>
        <label>下一步执行日期<input v-model="projectForm.actionDate" type="date" /></label>
        <label class="planning-wide">下一步<input v-model="projectForm.nextStep" maxlength="200" :required="Boolean(projectForm.actionDate)" /></label>
        <div class="planning-actions planning-wide">
          <button class="primary-button" type="submit" :disabled="saving">保存项目</button>
          <button class="secondary-button" type="button" @click="projectForm = undefined">取消</button>
        </div>
      </form>
    </section>

    <section class="panel planning-panel" aria-labelledby="contacts">
      <div class="planning-header">
        <h2 id="contacts">人脉管理</h2>
        <AddButton label="新建联系人" @click="startContact" />
      </div>
      <ul v-if="data.contacts.length" class="planning-menu">
        <li v-for="contact in data.contacts" :key="contact.id">
          <RouterLink :to="{ name: 'career', query: { contact: contact.id } }" :aria-current="contact.id === selectedContact?.id ? 'true' : undefined">
            {{ contact.name }}
            <span v-if="contact.nextDate" class="planning-meta">下次跟进 {{ contact.nextDate }}</span>
          </RouterLink>
        </li>
      </ul>
      <p v-else class="planning-empty">暂无联系人</p>

      <form v-if="contactForm" class="planning-form planning-subsection" aria-label="联系人资料" @submit.prevent="submitContact">
        <label>联系人姓名<input v-model="contactForm.name" maxlength="190" required /></label>
        <label>联系频率（天）<input v-model.number="contactForm.frequency" type="number" min="1" max="3650" /></label>
        <label class="planning-wide">认识背景<textarea v-model="contactForm.background" rows="2" maxlength="2000" /></label>
        <label>下次跟进日期<input v-model="contactForm.nextDate" type="date" /></label>
        <div class="planning-actions planning-wide">
          <button class="primary-button" type="submit" :disabled="saving">保存联系人</button>
          <button class="secondary-button" type="button" @click="contactForm = undefined">取消</button>
        </div>
      </form>

      <section v-if="selectedContact" class="planning-subsection" aria-labelledby="selected-contact">
        <div class="planning-header">
          <h3 id="selected-contact" ref="selected-contact" tabindex="-1">{{ selectedContact.name }}</h3>
          <div class="planning-actions">
            <button class="secondary-button" type="button" @click="editContact(selectedContact)">编辑联系人</button>
            <DeleteRecordButton
              :key="selectedContact.id" resource="career-contacts" :id="selectedContact.id" label="删除联系人" :name="selectedContact.name" :disabled="saving"
              details="此联系人的沟通历史也会删除。已安排的跟进会保留在首页的对应日期，归为临时事项。"
              @deleted="careerRecordDeleted('contact', selectedContact.id)"
            />
            <AddButton label="记录沟通" text variant="primary" @click="editCommunication()" />
          </div>
        </div>
        <dl class="planning-facts">
          <template v-if="selectedContact.background"><dt>认识背景</dt><dd>{{ selectedContact.background }}</dd></template>
          <template v-if="selectedContact.frequency"><dt>联系频率</dt><dd>每 {{ selectedContact.frequency }} 天</dd></template>
          <template v-if="selectedContact.nextDate"><dt>下次跟进</dt><dd>{{ selectedContact.nextDate }}</dd></template>
        </dl>
        <TaskProgress
          class="career-progress" label="跟进事项进度" :completed="completedFollowUps"
          :total="followUps.length" unit="项跟进" empty="暂无跟进事项"
        />
        <ActionLinkPicker
          :key="selectedContact.id"
          :source="{ kind: 'contact', sourceId: selectedContact.id }"
          :linked-action-id="selectedContact.actionId"
          :allow-link="!selectedContact.actionId"
          :disabled="saving"
          pending-only
          @updated="load"
        />
        <form v-if="communicationForm" class="planning-form" aria-label="沟通记录" @submit.prevent="submitCommunication">
          <label>沟通日期<input v-model="communicationForm.date" type="date" required /></label>
          <label>沟通所属联系人
            <select v-model="communicationForm.contactId" :disabled="saving || communicationForm.linked" @change="communicationForm.actionId = undefined" required>
              <option v-for="item in data.contacts" :key="item.id" :value="item.id">{{ item.name }}</option>
            </select>
          </label>
          <label v-if="!communicationForm.id">安排下次跟进<input v-model="communicationForm.nextDate" type="date" /></label>
          <label class="planning-wide">沟通要点<textarea v-model="communicationForm.notes" rows="3" maxlength="2000" required /></label>
          <p v-if="communicationForm.actionId" class="planning-meta planning-wide">保存时将完成所关联的跟进事项。</p>
          <p v-else-if="communicationForm.linked" class="planning-meta planning-wide">这条记录的联系人与已完成的跟进事项相同。</p>
          <div class="planning-actions planning-wide">
            <button class="primary-button" type="submit" :disabled="saving">保存沟通</button>
            <button v-if="communicationContact?.frequency && !communicationForm.id" class="secondary-button" type="button" @click="useFrequency">
              按频率填写下次日期
            </button>
            <button class="secondary-button" type="button" @click="communicationForm = undefined">取消</button>
          </div>
        </form>
        <MoveRecordForm
          v-else :key="selectedContact.id" label="其他联系人的独立沟通" button="移入现有沟通"
          :choices="otherCommunications" :saving="saving" @move="moveCommunicationToContact"
        />
        <div class="planning-subsection">
          <h4>沟通历史</h4>
          <ul v-if="communications.length" class="planning-action-list">
            <li v-for="record in communications" :key="record.id" class="communication-note hover-row">
              <div class="planning-header">
                <time :datetime="record.date">{{ record.date }}</time>
                <RowActions label="沟通操作">
                  <button
                    class="icon-button" type="button" aria-label="更正沟通" data-tooltip="更正沟通" @click="editCommunication(record)"
                  ><AppIcon name="edit" /></button>
                  <DeleteRecordButton
                    resource="career-communications" :id="record.id" label="删除沟通" :disabled="saving"
                    :details="record.actionId ? '已完成的跟进事项会保留。' : undefined" @deleted="communicationDeleted(record.id)"
                  />
                </RowActions>
              </div>
              <p>{{ record.notes }}</p>
            </li>
          </ul>
          <p v-else class="planning-empty">暂无沟通记录</p>
        </div>
      </section>
    </section>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.career-progress { margin-top: 12px; }

.career-board { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-6); margin-top: var(--space-5); }
.career-column { border: 0; background: transparent; padding: 0; }
.career-column ul { padding: 0; list-style: none; margin-top: var(--space-2); display: grid; gap: var(--space-1); }
.career-card {
  position: relative;
  display: grid;
  gap: var(--space-1);
  padding: var(--space-2) var(--space-8) var(--space-2) var(--space-3);
  border-radius: var(--radius-sm);
  background: transparent;
  text-decoration: none;
  overflow-wrap: anywhere;
}
.career-card strong { font-size: var(--text-small); font-weight: 500; }
.career-card-arrow {
  position: absolute;
  top: 50%;
  right: var(--space-2);
  color: var(--faint);
  transform: translateY(-50%);
}
.career-card:hover { background: var(--surface-hover); }
.career-card:hover .career-card-arrow { color: var(--ink); }
.career-card[aria-current="true"] { background: var(--accent-soft); }
.career-card :is(span, time) { color: var(--muted); font-size: var(--text-caption); }
.communication-note p { margin-top: 4px; white-space: pre-wrap; overflow-wrap: anywhere; }
.career-todo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-1) var(--space-2); min-height: var(--space-10); }
.career-todo > label { display: flex; align-items: center; gap: var(--space-2); min-width: 0; overflow-wrap: anywhere; }
@media (max-width: 540px) {
  .career-board { grid-template-columns: minmax(0, 1fr); }
}
</style>

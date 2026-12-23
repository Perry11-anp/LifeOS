<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { projectStages, saveProject, saveProjectTodo } from '@/career'
import type { CareerData, Project, ProjectAction, ProjectTodo } from '@/career'
import ActionForm from '@/components/ActionForm.vue'
import ActionLinker from '@/components/ActionLinker.vue'
import ActionRow from '@/components/ActionRow.vue'
import AddMenu from '@/components/AddMenu.vue'
import DatePopover from '@/components/DatePopover.vue'
import RecordPicker from '@/components/RecordPicker.vue'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { FormDialog } from '@/components/ui/dialog'
import { EmptyState } from '@/components/ui/empty-state'
import { Facts } from '@/components/ui/facts'
import { Field } from '@/components/ui/field'
import { Icon } from '@/components/ui/icon'
import { Input } from '@/components/ui/input'
import { Panel } from '@/components/ui/panel'
import { TaskProgress } from '@/components/ui/progress'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { Select } from '@/components/ui/select'
import { toast } from '@/components/ui/toast'
import { confirmDelete } from '@/composables/delete'
import { drop, put, useForm } from '@/composables/records'
import type { Records } from '@/composables/records'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import { newId, recordKey } from '@/new-records'
import { scheduleShortcuts } from '@/shortcuts'

const props = defineProps<{ project: Project; data: CareerData; records: Records<CareerData> }>()
const emit = defineEmits<{ edit: []; remove: [anchor: HTMLElement] }>()
const router = useRouter()

const stageOptions = computed(() => projectStages.map((value) => ({ value, label: t(`career.stage.${value}`) })))
const stage = computed({
  get: () => props.project.status,
  set: (status) => {
    const { id } = props.project
    void props.records.change(() => saveProject({ status }, id), ({ projects }) => put(projects, { id, status }))
  },
})
const todos = computed(() => props.data.todos.filter(({ projectId }) => projectId === props.project.id))
// Open steps first, then what is done with the latest on top.
const actions = computed(() => {
  const all = props.data.actions.filter((action): action is ProjectAction => action.kind === 'project' && action.projectId === props.project.id)
  return [...all.filter(({ completed }) => !completed), ...all.filter(({ completed }) => completed).reverse()]
})
const completed = computed(() => [...todos.value, ...actions.value].filter((item) => item.completed).length)

// ---------- Next step ----------
// One step is open at a time; the following one is planned when it is done.
const canPlan = computed(() => !props.project.actionId || props.project.actionCompleted)
const undated = computed(() => props.project.actionId ? '' : props.project.nextStep)
const planning = useForm<{ title: string; date: string }>()
const linking = ref(false)
const dating = ref<HTMLElement>()

function planStep(nextStep: string, actionDate: string) {
  const id = newId()
  const projectId = props.project.id
  return props.records.apply(
    () => saveProject({ nextStep, actionDate }, projectId, id),
    ({ actions }) => put(actions, { id, title: nextStep, date: actionDate, completed: false, kind: 'project', projectId }),
  )
}

function setDate(date: string) {
  void planStep(undated.value, date).catch((cause: Error) => toast(cause.message, { error: true }))
}

// ---------- To Do ----------
const draft = ref('')
const editing = useForm<Pick<ProjectTodo, 'id' | 'title' | 'projectId'>>()
const moving = ref(false)
const movable = computed(() => props.data.todos.filter(({ projectId }) => projectId !== props.project.id).map(({ id, title, projectId }) => ({
  id, label: title, note: props.data.projects.find((project) => project.id === projectId)?.name,
})))

function change(id: number, changes: Partial<ProjectTodo>) {
  return props.records.change(() => saveProjectTodo(changes, id), ({ todos }) => put(todos, { id, ...changes }))
}

async function addTodo() {
  const title = draft.value.trim()
  if (!title) return
  const id = newId()
  const values = { projectId: props.project.id, title }
  draft.value = ''
  if (!await props.records.change(() => saveProjectTodo(values, id), ({ todos }) => put(todos, { id, completed: false, ...values }))) draft.value ||= title
}

function submitTodo() {
  const { id, title, projectId } = editing.draft!
  const values = { title: title.trim(), projectId }
  void editing.send(() => props.records.apply(() => saveProjectTodo(values, id), ({ todos }) => put(todos, { id, ...values })))
  if (projectId !== props.project.id) void router.replace({ name: 'career', query: { project: projectId } })
}

function moveHere(id: number) {
  moving.value = false
  void change(id, { projectId: props.project.id })
}

async function removeTodo({ id, title }: ProjectTodo, anchor: HTMLElement) {
  if (await confirmDelete({ name: title, anchor, record: { resource: 'career-todos', id } })) await props.records.load(({ todos }) => drop(todos, id))
}
</script>

<template>
  <Panel :title="project.name">
    <template #actions>
      <RowActions
        visible :name="project.name" :items="[
          { label: t('career.editProject'), icon: 'edit', run: () => emit('edit') },
          { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => emit('remove', anchor) },
        ]"
      />
    </template>
    <div><SegmentedControl v-model="stage" :label="t('career.stageLabel')" :options="stageOptions" /></div>
    <TaskProgress :label="t('career.projectProgress')" :completed="completed" :total="todos.length + actions.length" />
    <Facts :items="[{ label: t('career.delivery'), value: project.delivery }, { label: t('career.deadline'), value: project.deadline && formatDate(project.deadline) }]" />
  </Panel>

  <Panel :title="t('career.steps')">
    <template v-if="canPlan" #actions>
      <AddMenu
        :label="t('career.planStep')" :items="[
          { label: t('career.planStep'), icon: 'plus', run: () => planning.open({ title: '', date: data.today }) },
          { label: t('action.linkExisting'), icon: 'link', run: () => { linking = true } },
        ]"
      />
    </template>
    <RowList v-if="undated || actions.length">
      <Row v-if="undated" :title="undated">
        <template #meta><span>{{ t('career.undated') }}</span></template>
        <template #trailing><Button size="sm" icon="calendar" @click="dating = $event.currentTarget as HTMLElement">{{ t('career.setDate') }}</Button></template>
      </Row>
      <ActionRow v-for="action in actions" :key="recordKey('actions', action.id)" :records="records" :action="action" hide-source show-date can-unlink />
    </RowList>
    <EmptyState v-else size="sm" :title="t('career.noSteps')" />
    <DatePopover v-model:anchor="dating" :label="t('career.setDate')" :date="null" :shortcuts="scheduleShortcuts()" @pick="setDate" />
    <ActionForm :form="planning" :title="t('career.planStep')" :save="planStep" />
    <ActionLinker v-model:open="linking" :records="records" :source="{ kind: 'project', sourceId: project.id }" />
  </Panel>

  <Panel :title="t('career.todos')" :note="todos.length ? `${todos.filter((todo) => todo.completed).length} / ${todos.length}` : undefined">
    <template v-if="movable.length" #actions><Button variant="ghost" size="sm" icon="moveIn" @click="moving = true">{{ t('career.moveTodo') }}</Button></template>
    <RowList v-if="todos.length">
      <Row v-for="todo in todos" :key="recordKey('career-todos', todo.id)" :title="todo.title" :done="todo.completed">
        <template #leading>
          <Checkbox
            :model-value="todo.completed" :aria-label="t(todo.completed ? 'action.reopen' : 'action.complete', { title: todo.title })" @click="change(todo.id, { completed: !todo.completed })"
          />
        </template>
        <template #actions>
          <RowActions
            :name="todo.title" :items="[
              { label: t('common.edit'), icon: 'edit', run: () => editing.open({ ...todo }) },
              { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeTodo(todo, anchor) },
            ]"
          />
        </template>
      </Row>
    </RowList>
    <form class="relative" :aria-label="t('career.addTodo')" @submit.prevent="addTodo">
      <Icon name="plus" class="pointer-events-none absolute inset-y-0 left-2 my-auto text-faint-foreground" />
      <Input v-model="draft" class="rounded-full pr-13 pl-6" maxlength="200" enterkeyhint="done" :aria-label="t('career.todoName')" :placeholder="t('career.addTodo')" />
      <Button v-if="draft.trim()" type="submit" variant="primary" size="sm" class="absolute inset-y-1 right-1 h-auto animate-fade-in">{{ t('common.add') }}</Button>
    </form>
    <RecordPicker :open="moving" :title="t('career.moveTodo')" :items="movable" :empty="t('career.nothingToMove')" @pick="moveHere" @close="moving = false" />
    <FormDialog :open="Boolean(editing.draft)" :title="t('career.editTodo')" :submit-label="t('career.saveTodo')" :error="editing.error" @submit="submitTodo" @close="editing.close()">
      <template v-if="editing.draft">
        <Field :label="t('career.todoName')"><Input v-model="editing.draft.title" maxlength="200" required autofocus /></Field>
        <Field v-if="data.projects.length > 1" :label="t('career.todoProject')"><Select v-model="editing.draft.projectId" :options="data.projects.map(({ id, name }) => ({ value: id, label: name }))" /></Field>
      </template>
    </FormDialog>
  </Panel>
</template>

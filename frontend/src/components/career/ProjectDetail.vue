<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { createProjectTodo, projectStages, saveProject, setProjectTodoCompleted, updateProjectTodo } from '@/career'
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
import { useChoice, useSaving } from '@/composables/records'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import { scheduleShortcuts } from '@/shortcuts'

const props = defineProps<{ project: Project; data: CareerData; refresh: () => Promise<void> }>()
const emit = defineEmits<{ edit: []; remove: [anchor: HTMLElement] }>()
const router = useRouter()
const { saving, formError, save, change } = useSaving(props.refresh)

const stageOptions = computed(() => projectStages.map((value) => ({ value, label: t(`career.stage.${value}`) })))
const stage = useChoice(() => props.project, 'status', (id, status) => change(() => saveProject({ status }, id)))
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
const planning = ref(false)
const linking = ref(false)
const dating = ref<HTMLElement>()

async function planStep(nextStep: string, actionDate: string) {
  await saveProject({ nextStep, actionDate }, props.project.id)
  await props.refresh()
}

// ---------- To Do ----------
const draft = ref('')
const editing = ref<Pick<ProjectTodo, 'id' | 'title' | 'projectId'>>()
const moving = ref(false)
const movable = computed(() => props.data.todos.filter(({ projectId }) => projectId !== props.project.id).map(({ id, title, projectId }) => ({
  id, label: title, note: props.data.projects.find((project) => project.id === projectId)?.name,
})))
// A tick shows at once and is saved behind it; several can be on their way.
const ticks = ref<Record<number, boolean>>({})

async function toggle(todo: ProjectTodo, event: MouseEvent) {
  if (todo.id in ticks.value) return event.preventDefault()
  ticks.value[todo.id] = !todo.completed
  try {
    await setProjectTodoCompleted(todo.id, !todo.completed)
    await props.refresh()
  } catch (cause) {
    toast((cause as Error).message, { error: true })
  } finally {
    delete ticks.value[todo.id]
  }
}

function addTodo() {
  const title = draft.value.trim()
  if (!title) return
  void change(async () => {
    await createProjectTodo(props.project.id, title)
    draft.value = ''
  })
}

function submitTodo() {
  const { id, title, projectId } = editing.value!
  void save(async () => {
    await updateProjectTodo(id, { title: title.trim(), projectId })
    editing.value = undefined
    if (projectId !== props.project.id) await router.replace({ name: 'career', query: { project: projectId } })
  })
}

function moveHere(id: number) {
  void save(async () => {
    await updateProjectTodo(id, { projectId: props.project.id })
    moving.value = false
  })
}

async function removeTodo({ id, title }: ProjectTodo, anchor: HTMLElement) {
  if (await confirmDelete({ name: title, anchor, record: { resource: 'career-todos', id } })) await props.refresh()
}
</script>

<template>
  <Panel :title="project.name">
    <template #actions>
      <RowActions
        visible :name="project.name" :disabled="saving" :items="[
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
          { label: t('career.planStep'), icon: 'plus', run: () => { planning = true } },
          { label: t('action.linkExisting'), icon: 'link', run: () => { linking = true } },
        ]"
      />
    </template>
    <RowList v-if="undated || actions.length">
      <Row v-if="undated" :title="undated">
        <template #meta><span>{{ t('career.undated') }}</span></template>
        <template #trailing><Button size="sm" icon="calendar" :disabled="saving" @click="dating = $event.currentTarget as HTMLElement">{{ t('career.setDate') }}</Button></template>
      </Row>
      <ActionRow v-for="action in actions" :key="action.id" :action="action" hide-source show-date can-unlink @updated="refresh" @deleted="refresh" />
    </RowList>
    <EmptyState v-else size="sm" :title="t('career.noSteps')" />
    <DatePopover v-model:anchor="dating" :label="t('career.setDate')" :date="null" :shortcuts="scheduleShortcuts()" @pick="change(() => saveProject({ actionDate: $event }, project.id))" />
    <ActionForm v-model:open="planning" :title="t('career.planStep')" :date="data.today" :save="planStep" />
    <ActionLinker v-model:open="linking" :source="{ kind: 'project', sourceId: project.id }" @updated="refresh" />
  </Panel>

  <Panel :title="t('career.todos')" :note="todos.length ? `${todos.filter((todo) => todo.completed).length} / ${todos.length}` : undefined">
    <template v-if="movable.length" #actions><Button variant="ghost" size="sm" icon="moveIn" @click="moving = true">{{ t('career.moveTodo') }}</Button></template>
    <RowList v-if="todos.length">
      <Row v-for="todo in todos" :key="todo.id" :title="todo.title" :done="ticks[todo.id] ?? todo.completed">
        <template #leading>
          <Checkbox
            :model-value="ticks[todo.id] ?? todo.completed" :aria-label="t(todo.completed ? 'action.reopen' : 'action.complete', { title: todo.title })" @click="toggle(todo, $event)"
          />
        </template>
        <template #actions>
          <RowActions
            :name="todo.title" :disabled="saving" :items="[
              { label: t('common.edit'), icon: 'edit', run: () => { editing = { ...todo } } },
              { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeTodo(todo, anchor) },
            ]"
          />
        </template>
      </Row>
    </RowList>
    <form class="relative" :aria-label="t('career.addTodo')" @submit.prevent="addTodo">
      <Icon name="plus" class="pointer-events-none absolute inset-y-0 left-2 my-auto text-faint-foreground" />
      <Input v-model="draft" class="rounded-full pr-13 pl-6" maxlength="200" enterkeyhint="done" :aria-label="t('career.todoName')" :placeholder="t('career.addTodo')" />
      <Button v-if="draft.trim()" type="submit" variant="primary" size="sm" class="absolute inset-y-1 right-1 h-auto animate-fade-in" :loading="saving">{{ t('common.add') }}</Button>
    </form>
    <RecordPicker :open="moving" :title="t('career.moveTodo')" :items="movable" :empty="t('career.nothingToMove')" :busy="saving" :error="formError" @pick="moveHere" @close="moving = false" />
    <FormDialog :open="Boolean(editing)" :title="t('career.editTodo')" :submit-label="t('career.saveTodo')" :busy="saving" :error="formError" @submit="submitTodo" @close="editing = undefined">
      <template v-if="editing">
        <Field :label="t('career.todoName')"><Input v-model="editing.title" maxlength="200" required autofocus /></Field>
        <Field v-if="data.projects.length > 1" :label="t('career.todoProject')"><Select v-model="editing.projectId" :options="data.projects.map(({ id, name }) => ({ value: id, label: name }))" /></Field>
      </template>
    </FormDialog>
  </Panel>
</template>

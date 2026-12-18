<script setup lang="ts">
import { computed, ref } from 'vue'
import { request, updateAction } from '../../api'
import ActionLinkPicker from '../../components/ActionLinkPicker.vue'
import MoveRecordForm from '../../components/MoveRecordForm.vue'
import type { CollectionStore, Row } from '../../collection/collection'
import FieldValue from '../../collection/FieldValue.vue'
import type { ProjectTodo } from '../../career'
import { saveRecord } from '../../planning'
import AppMenu from '../../ui/AppMenu.vue'
import { confirmDanger } from '../../ui/confirm'
import { useChange } from '../../ui/focus'
import InlineText from '../../ui/InlineText.vue'
import { actionsOf, career, todosOf } from './collection'
import type { ProjectRow } from './collection'

// A project's to-dos and daily actions, its next step among them: ticked off, renamed, deleted or brought in here.
const props = defineProps<{ store: CollectionStore; row: Row }>()
const project = computed(() => props.row as ProjectRow)
const field = props.store.collection.fields.find((item) => item.key === 'tasks')!
const others = computed(() => career.value?.todos.filter((todo) => todo.projectId !== project.value.id).map((todo) => ({
  id: todo.id, label: `${todo.title} · ${career.value?.projects.find(({ id }) => id === todo.projectId)?.name}`,
})) ?? [])
const title = ref('')
const { busy, error, run } = useChange(() => props.store.load())
const saveTodo = (change: object, id?: number) => run(() => saveRecord('/api/career-todos', change, id))

const menu = (todo: ProjectTodo) => [{
  label: '删除 To Do', danger: true,
  run: () => void run(() => confirmDanger({
    title: `删除「${todo.title}」？`, details: ['删除后无法恢复。'], action: '删除 To Do',
    run: () => request(`/api/career-todos/${todo.id}`, '删除失败，请重试。', { method: 'DELETE' }, true),
  })),
}]
</script>

<template>
  <div class="property-editor">
    <FieldValue :field="field" :row="row" />
    <ul class="property-list">
      <li v-for="todo in todosOf(project.id)" :key="`todo-${todo.id}`">
        <input
          type="checkbox" :checked="todo.completed" :disabled="busy" :aria-label="todo.title"
          @click.prevent="saveTodo({ completed: !todo.completed }, todo.id)"
        />
        <InlineText
          class="property-item" :class="{ 'property-done': todo.completed }" kind="text" :value="todo.title" required
          maxlength="200" :aria-label="`To Do 名称：${todo.title}`" @commit="(value) => saveTodo({ title: value }, todo.id)"
        />
        <span class="row-menu"><AppMenu :label="`「${todo.title}」的更多操作`" :items="menu(todo)" /></span>
      </li>
      <li v-for="action in actionsOf('project', project.id)" :key="`action-${action.id}`">
        <input
          type="checkbox" :checked="action.completed" :disabled="busy" :aria-label="action.title"
          @click.prevent="run(() => updateAction(action.id, { completed: !action.completed }))"
        />
        <span class="property-item">
          <span :class="{ 'property-done': action.completed }">{{ action.title }}</span>
          <span class="property-meta">
            <time :datetime="action.date">{{ action.date }}</time> · {{ action.id === project.actionId ? '下一步' : '每日行动' }}
          </span>
        </span>
      </li>
    </ul>
    <form class="property-form" @submit.prevent="run(async () => { await saveRecord('/api/career-todos', { projectId: project.id, title }); title = '' })">
      <input v-model.trim="title" maxlength="200" required aria-label="To Do 名称" placeholder="新的 To Do" :readonly="busy" />
      <button class="secondary-button" type="submit" :disabled="busy || !title">添加 To Do</button>
    </form>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <MoveRecordForm
      label="其他项目的 To Do" button="移入现有 To Do" :choices="others" :saving="busy"
      @move="(id) => saveTodo({ projectId: project.id }, id)"
    />
    <ActionLinkPicker
      :source="{ kind: 'project', sourceId: project.id }" :linked-action-id="project.actionId"
      :allow-link="!project.actionId || project.actionCompleted" :disabled="busy" @updated="store.load()"
    />
  </div>
</template>

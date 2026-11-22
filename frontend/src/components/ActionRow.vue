<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { updateAction } from '../api'
import type { Action } from '../api'

const props = defineProps<{ action: Action }>()
const emit = defineEmits<{ updated: [action: Action] }>()

const editing = ref(false)
const draft = ref('')
const pending = ref(false)
const errorMessage = ref('')
const editInput = ref<HTMLInputElement>()
const editButton = ref<HTMLButtonElement>()

async function startEdit() {
  draft.value = props.action.title
  editing.value = true
  errorMessage.value = ''
  await nextTick()
  editInput.value?.focus()
  editInput.value?.select()
}

async function closeEdit() {
  editing.value = false
  errorMessage.value = ''
  await nextTick()
  editButton.value?.focus()
}

async function save(update: Parameters<typeof updateAction>[1]) {
  if (pending.value) return false

  pending.value = true
  errorMessage.value = ''
  try {
    const updated = await updateAction(props.action.id, update)
    emit('updated', updated)
    return true
  } catch (error) {
    errorMessage.value = (error as Error).message
    return false
  } finally {
    pending.value = false
  }
}

async function saveTitle() {
  const title = draft.value.trim()
  if (title && (await save({ title }))) await closeEdit()
}
</script>

<template>
  <li class="action-row">
    <form v-if="editing" class="edit-form" @submit.prevent="saveTitle">
      <label :for="`edit-action-${action.id}`">修改事项名称</label>
      <div class="form-controls">
        <input
          :id="`edit-action-${action.id}`"
          ref="editInput"
          v-model="draft"
          type="text"
          maxlength="200"
          autocomplete="off"
          :readonly="pending"
        />
        <button type="submit" class="primary-button" :disabled="pending || !draft.trim()">
          {{ pending ? '正在保存…' : '保存更正' }}
        </button>
        <button type="button" class="secondary-button" :disabled="pending" @click="closeEdit">
          取消
        </button>
      </div>
    </form>
    <div v-else class="action-controls">
      <input
        class="action-checkbox"
        type="checkbox"
        :checked="action.completed"
        :aria-disabled="pending"
        :aria-label="
          action.completed ? `将「${action.title}」恢复为待完成` : `为「${action.title}」标记完成`
        "
        @click.prevent="save({ completed: !action.completed })"
      />
      <div class="action-details">
        <p class="action-title" :class="{ completed: action.completed }">{{ action.title }}</p>
        <p class="action-source">临时事项</p>
      </div>
      <button
        ref="editButton"
        type="button"
        class="secondary-button"
        :disabled="pending"
        @click="startEdit"
      >
        更正
      </button>
    </div>
    <p v-if="errorMessage" class="error-message" role="alert">{{ errorMessage }}</p>
  </li>
</template>

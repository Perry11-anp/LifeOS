<script setup lang="ts">
import { ref } from 'vue'
import type { Action } from '../../api'
import { createPlannedAction, patchPlannedAction } from '../../planning'
import FormDialog from '../FormDialog.vue'

const props = defineProps<{ monthGoalId: number; defaultDate: string; action?: Action }>()
const emit = defineEmits<{ saved: [action: Action]; cancelled: [] }>()
const title = ref(props.action?.title ?? '')
const date = ref(props.action?.date ?? props.defaultDate)
const completed = ref(props.action?.completed ?? false)
const pending = ref(false)
const errorMessage = ref('')

async function submit() {
  if (pending.value || !title.value.trim() || !date.value) return
  pending.value = true
  errorMessage.value = ''
  try {
    const content = { title: title.value.trim(), date: date.value }
    const saved = props.action
      ? await patchPlannedAction(props.action.id, { ...content, completed: completed.value })
      : await createPlannedAction({ ...content, kind: 'plan', monthGoalId: props.monthGoalId })
    emit('saved', saved)
  } catch (error) {
    errorMessage.value = (error as Error).message
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <FormDialog
    open :title="action ? '更正行动' : '安排每日行动'" submit-label="保存行动" :submit-disabled="!title.trim()"
    :busy="pending" :error="errorMessage" @submit="submit" @close="emit('cancelled')"
  >
    <label>行动名称<input v-model="title" maxlength="200" :readonly="pending" required /></label>
    <label>执行日期<input v-model="date" type="date" max="9999-12-31" :readonly="pending" required /></label>
    <label v-if="action" class="planning-check"><input v-model="completed" type="checkbox" :disabled="pending" /> 行动已完成</label>
  </FormDialog>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Action } from '../api'
import { saveLibraryAction } from '../library'
import ActionRow from './ActionRow.vue'
import ActionLinkPicker from './ActionLinkPicker.vue'
import FormDialog from './FormDialog.vue'
import TaskProgress from './TaskProgress.vue'

const props = defineProps<{
  today: string; source: Parameters<typeof saveLibraryAction>[0]; actions: Action[]; label: string
}>()
const emit = defineEmits<{ updated: [] }>()
const draft = ref<{ title: string; date: string }>()
const saving = ref(false)
const error = ref('')
const completedActions = computed(() => props.actions.filter((action) => action.completed).length)

async function submit() {
  const entry = draft.value
  if (saving.value || !entry) return
  saving.value = true
  error.value = ''
  try {
    await saveLibraryAction(props.source, entry.title, entry.date)
    draft.value = undefined
    emit('updated')
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="planning-subsection" aria-label="行动安排">
    <div class="planning-header">
      <h4>行动安排</h4>
      <button class="secondary-button" type="button" @click="draft = { title: '', date: today }; error = ''">{{ label }}</button>
    </div>
    <TaskProgress label="行动完成进度" :completed="completedActions" :total="actions.length" empty="还没有安排的行动。" />
    <ActionLinkPicker
      :source="{ kind: source.kind, sourceId: source.kind === 'learning' ? source.resourceId : source.hobbyId }"
      :disabled="saving"
      @updated="emit('updated')"
    />
    <ul v-if="actions.length" class="planning-action-list">
      <ActionRow
        v-for="action in actions"
        :key="action.id"
        :action="action"
        hide-source
        show-date
        can-unlink
        @updated="emit('updated')"
        @deleted="emit('updated')"
      />
    </ul>
    <FormDialog
      :open="Boolean(draft)" :title="label" submit-label="保存行动" :busy="saving" :error="error"
      @submit="submit" @close="draft = undefined"
    >
      <template v-if="draft">
        <label>行动名称<input v-model="draft.title" maxlength="200" required /></label>
        <label>执行日期<input v-model="draft.date" type="date" required /></label>
      </template>
    </FormDialog>
  </section>
</template>

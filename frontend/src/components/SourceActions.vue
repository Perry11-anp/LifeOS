<script setup lang="ts">
import { ref } from 'vue'
import type { Action } from '../api'
import type { CollectionStore, Row } from '../collection/collection'
import FieldValue from '../collection/FieldValue.vue'
import { saveRecord } from '../planning'
import { useChange } from '../ui/focus'
import ActionRow from './ActionRow.vue'

/** A learning resource or a hobby with the daily actions planned for it. */
export type SourceRow = Row & { actions: Action[]; today: string }

// Actions are added here, then ticked off, corrected, unlinked or deleted with the home page's row.
const props = defineProps<{ store: CollectionStore; row: Row }>()
const record = props.row as SourceRow
const field = props.store.collection.fields.find((item) => item.key === 'actions')!
const title = ref('')
const date = ref(record.today)
const { busy, error, run } = useChange(() => props.store.load())

function add() {
  const source = props.store.collection.name === 'hobbies' ? { kind: 'hobby', hobbyId: record.id } : { kind: 'learning', resourceId: record.id }
  void run(async () => {
    await saveRecord('/api/actions', { ...source, title: title.value, date: date.value })
    title.value = ''
  })
}
</script>

<template>
  <div class="property-editor">
    <FieldValue :field="field" :row="row" />
    <ul v-if="(row as SourceRow).actions.length" class="planning-action-list source-actions">
      <ActionRow
        v-for="action in (row as SourceRow).actions" :key="action.id" :action="action" hide-source show-date can-unlink
        @updated="store.load()" @deleted="store.load()"
      />
    </ul>
    <form class="property-form" @submit.prevent="add">
      <input v-model.trim="title" maxlength="200" required aria-label="行动名称" placeholder="新的行动" :readonly="busy" />
      <input v-model="date" type="date" required aria-label="执行日期" :readonly="busy" />
      <button class="secondary-button" type="submit" :disabled="busy || !title">安排行动</button>
    </form>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.source-actions {
  width: 100%;
}
</style>

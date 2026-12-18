<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import type { CollectionStore, Row } from '../../collection/collection'
import FieldValue from '../../collection/FieldValue.vue'
import type { AnnualGoal } from '../../planning'

// A goal is reached by a number, such as 5 songs, or simply marked done. The number's parts save together once the
// target and its unit are both there.
const props = defineProps<{ store: CollectionStore; row: Row }>()
const goal = props.row as AnnualGoal
const field = props.store.collection.fields.find((item) => item.key === 'outcome')!
const counted = ref(goal.target !== null)
const draft = reactive({ achieved: goal.achieved ?? 0, target: goal.target, unit: goal.unit ?? '' })
const error = ref('')

async function save(change: Partial<AnnualGoal>) {
  error.value = ''
  try {
    await props.store.update(goal.id, change)
  } catch (cause) {
    error.value = (cause as Error).message
  }
}

const complete = computed(() => Boolean(draft.unit.trim() && draft.target && draft.target > 0))

function saveCount() {
  if (complete.value) void save({ unit: draft.unit.trim(), target: draft.target, achieved: draft.achieved || 0 })
}

function count(event: Event) {
  if (!(event.target as HTMLInputElement).checked) void save({ unit: null, target: null, achieved: null })
}
</script>

<template>
  <div class="goal-outcome">
    <FieldValue :field="field" :row="row" />
    <label class="goal-check"><input v-model="counted" type="checkbox" @change="count" />数量型目标</label>
    <form v-if="counted" class="goal-count" @change="saveCount" @submit.prevent="saveCount">
      <label>已达成<input v-model.number="draft.achieved" type="number" min="0" step="any" /></label>
      <label>目标值<input v-model.number="draft.target" type="number" min="0" step="any" required /></label>
      <label>单位<input v-model="draft.unit" maxlength="50" required /></label>
    </form>
    <p v-if="counted && !complete" class="goal-hint">填写大于零的目标值和单位后保存。</p>
    <label v-if="!counted" class="goal-check">
      <input type="checkbox" :checked="goal.completed" @change="save({ completed: ($event.target as HTMLInputElement).checked })" />
      年度目标已完成
    </label>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.goal-outcome {
  display: grid;
  justify-items: start;
  gap: var(--space-2);
  padding: 5px var(--space-2);
  font-size: var(--text-small);
}

.goal-check {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
}

.goal-count {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2) var(--space-3);
}

.goal-count label {
  display: grid;
  gap: var(--space-1);
  color: var(--muted);
}

.goal-hint {
  color: var(--muted);
}

.goal-count input {
  width: 7rem;
}
</style>

<script setup lang="ts">
import { ref } from 'vue'
import { saveAnnualGoal } from '../../planning'
import type { AnnualGoal, Dream } from '../../planning'

const props = defineProps<{ year: number; dreams: Dream[]; goal?: AnnualGoal; initialDreamId?: number }>()
const emit = defineEmits<{ saved: [goal: AnnualGoal]; cancelled: [] }>()
const draft = ref<Omit<AnnualGoal, 'id'>>({
  year: props.year,
  title: props.goal?.title ?? '',
  dreamId: props.goal?.dreamId ?? props.initialDreamId ?? null,
  criteria: props.goal?.criteria ?? '',
  priority: props.goal?.priority ?? '',
  unit: props.goal?.unit ?? null,
  target: props.goal?.target ?? null,
  achieved: props.goal?.achieved ?? null,
  progress: props.goal?.progress ?? '',
  completed: props.goal?.completed ?? false,
})
const quantitative = ref(props.goal?.target != null)
const pending = ref(false)
const errorMessage = ref('')

async function submit() {
  if (pending.value || !draft.value.title.trim()) return
  errorMessage.value = ''

  const unit = quantitative.value ? draft.value.unit?.trim() || null : null
  const target = quantitative.value ? Number(draft.value.target) : null
  const achieved = quantitative.value ? Number(draft.value.achieved) : null
  if (quantitative.value && (!unit || !target || target < 0)) {
    errorMessage.value = '请填写单位和大于零的目标值。'
    return
  }

  pending.value = true
  try {
    const saved = await saveAnnualGoal({
      ...draft.value, unit, target, achieved, completed: !quantitative.value && draft.value.completed,
    }, props.goal?.id)
    emit('saved', saved)
  } catch (error) {
    errorMessage.value = (error as Error).message
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <form class="planning-form" @submit.prevent="submit">
    <label class="planning-wide">年度目标名称<input v-model="draft.title" maxlength="200" :readonly="pending" required /></label>
    <label>
      关联理想
      <select v-model="draft.dreamId" aria-label="关联理想" :disabled="pending">
        <option :value="null">不关联理想</option>
        <option v-for="dream in dreams" :key="dream.id" :value="dream.id">{{ dream.title }}</option>
      </select>
    </label>
    <label>优先级<input v-model.trim="draft.priority" maxlength="50" :readonly="pending" /></label>
    <label class="planning-check"><input v-model="quantitative" type="checkbox" :disabled="pending" /> 数量型目标</label>
    <label class="planning-wide">达成标准<textarea v-model="draft.criteria" rows="2" maxlength="2000" :readonly="pending"></textarea></label>
    <template v-if="quantitative">
      <label class="planning-wide">单位<input v-model="draft.unit" maxlength="50" :readonly="pending" required /></label>
      <label>目标值<input v-model.number="draft.target" type="number" min="0" step="any" :readonly="pending" required /></label>
      <label>已达成值<input v-model.number="draft.achieved" type="number" min="0" step="any" :readonly="pending" placeholder="0" /></label>
    </template>
    <label class="planning-wide">阶段成果<textarea v-model="draft.progress" rows="3" maxlength="2000" :readonly="pending"></textarea></label>
    <label v-if="!quantitative" class="planning-check planning-wide">
      <input v-model="draft.completed" type="checkbox" :disabled="pending" /> 年度目标已完成
    </label>
    <div class="planning-actions planning-wide">
      <button type="submit" class="primary-button" :disabled="pending || !draft.title.trim()">保存年度目标</button>
      <button type="button" class="secondary-button" :disabled="pending" @click="emit('cancelled')">取消</button>
    </div>
    <p v-if="errorMessage" class="error-message planning-wide" role="alert">{{ errorMessage }}</p>
  </form>
</template>

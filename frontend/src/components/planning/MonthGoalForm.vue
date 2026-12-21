<script setup lang="ts">
import { ref } from 'vue'
import { saveMonthGoal } from '../../planning'
import type { AnnualGoal, MonthGoal } from '../../planning'
import FormDialog from '../FormDialog.vue'

const props = defineProps<{ annualGoalId: number; annualGoals: AnnualGoal[]; year: number; defaultMonth: string; monthGoal?: MonthGoal }>()
const emit = defineEmits<{ saved: [goal: MonthGoal]; cancelled: [] }>()
const year = String(props.year).padStart(4, '0')
const draft = ref<Omit<MonthGoal, 'id'>>({
  annualGoalId: props.annualGoalId,
  month: props.monthGoal?.month ?? `${year}-${props.defaultMonth}`,
  title: props.monthGoal?.title ?? '',
  expected: props.monthGoal?.expected ?? '',
  review: props.monthGoal?.review ?? '',
})
const pending = ref(false)
const errorMessage = ref('')

async function submit() {
  if (pending.value || !draft.value.title.trim()) return
  pending.value = true
  errorMessage.value = ''
  try {
    emit('saved', await saveMonthGoal(draft.value, props.monthGoal?.id))
  } catch (error) {
    errorMessage.value = (error as Error).message
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <FormDialog
    open :title="monthGoal ? '编辑月目标' : '新建月目标'" submit-label="保存月目标" :submit-disabled="!draft.title.trim()"
    :busy="pending" :error="errorMessage" @submit="submit" @close="emit('cancelled')"
  >
    <label>月目标名称<input v-model="draft.title" maxlength="200" :readonly="pending" required /></label>
    <label>
      所属年度目标
      <select v-model="draft.annualGoalId" :disabled="pending" required>
        <option v-for="goal in annualGoals" :key="goal.id" :value="goal.id">{{ goal.title }}</option>
      </select>
    </label>
    <label>
      计划月份
      <input v-model="draft.month" type="month" :min="`${year}-01`" :max="`${year}-12`" :readonly="pending" required />
    </label>
    <label>预期成果<textarea v-model="draft.expected" rows="2" maxlength="2000" :readonly="pending"></textarea></label>
    <label>月度回顾<textarea v-model="draft.review" rows="3" maxlength="2000" :readonly="pending"></textarea></label>
  </FormDialog>
</template>

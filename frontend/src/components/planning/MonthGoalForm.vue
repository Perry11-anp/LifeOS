<script setup lang="ts">
import { computed, ref } from 'vue'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { useSaving } from '@/composables/records'
import { t } from '@/i18n'
import { monthName } from '@/i18n/format'
import { saveMonthGoal } from '@/planning'
import type { AnnualGoal, MonthGoal } from '@/planning'

const props = defineProps<{ annualGoalId: number; goals: AnnualGoal[]; year: number; today: string; monthGoal?: MonthGoal }>()
const emit = defineEmits<{ saved: [goal: MonthGoal]; close: [] }>()

const months = computed(() => Array.from({ length: 12 }, (_, index) => {
  const value = `${String(props.year).padStart(4, '0')}-${String(index + 1).padStart(2, '0')}`
  return { value, label: monthName(value) }
}))
const draft = ref({
  annualGoalId: props.annualGoalId,
  month: props.monthGoal?.month ?? months.value[Number(props.today.slice(5, 7)) - 1]!.value,
  title: props.monthGoal?.title ?? '',
  expected: props.monthGoal?.expected ?? '',
  review: props.monthGoal?.review ?? '',
})
const { saving, formError, save } = useSaving()

function submit() {
  void save(async () => emit('saved', await saveMonthGoal({ ...draft.value, title: draft.value.title.trim() }, props.monthGoal?.id)))
}
</script>

<template>
  <FormDialog open :title="t(monthGoal ? 'plan.editMonth' : 'plan.newMonth')" :submit-label="t('plan.saveMonth')" :busy="saving" :error="formError" @submit="submit" @close="emit('close')">
    <Field :label="t('plan.monthName')"><Input v-model="draft.title" maxlength="200" required autofocus /></Field>
    <div class="grid gap-3 md:grid-cols-2">
      <Field :label="t('plan.month')"><Select v-model="draft.month" :options="months" /></Field>
      <Field v-if="monthGoal && goals.length > 1" :label="t('plan.monthGoalOf')"><Select v-model="draft.annualGoalId" :options="goals.map(({ id, title }) => ({ value: id, label: title }))" /></Field>
    </div>
    <Field :label="t('plan.expected')" optional><Textarea v-model="draft.expected" rows="2" maxlength="2000" /></Field>
    <Field v-if="monthGoal" :label="t('plan.review')" optional><Textarea v-model="draft.review" rows="3" maxlength="2000" /></Field>
  </FormDialog>
</template>

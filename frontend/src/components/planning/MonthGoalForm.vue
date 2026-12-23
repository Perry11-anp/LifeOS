<script setup lang="ts">
import { computed } from 'vue'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { t } from '@/i18n'
import { monthName } from '@/i18n/format'
import type { AnnualGoal } from '@/planning'
import { monthOfYear } from './goal-forms'
import type { MonthGoalDraft } from './goal-forms'

const draft = defineModel<MonthGoalDraft>({ required: true })
const props = defineProps<{ goals: AnnualGoal[]; year: number; error?: string }>()
const emit = defineEmits<{ submit: []; close: [] }>()

const months = computed(() => Array.from({ length: 12 }, (_, index) => {
  const value = monthOfYear(props.year, index + 1)
  return { value, label: monthName(value) }
}))
</script>

<template>
  <FormDialog open :title="t(draft.monthGoal ? 'plan.editMonth' : 'plan.newMonth')" :submit-label="t('plan.saveMonth')" :error="error" @submit="emit('submit')" @close="emit('close')">
    <Field :label="t('plan.monthName')"><Input v-model="draft.title" maxlength="200" required autofocus /></Field>
    <div class="grid gap-3 md:grid-cols-2">
      <Field :label="t('plan.month')"><Select v-model="draft.month" :options="months" /></Field>
      <Field v-if="draft.monthGoal && goals.length > 1" :label="t('plan.monthGoalOf')"><Select v-model="draft.annualGoalId" :options="goals.map(({ id, title }) => ({ value: id, label: title }))" /></Field>
    </div>
    <Field :label="t('plan.expected')" optional><Textarea v-model="draft.expected" rows="2" maxlength="2000" /></Field>
    <Field v-if="draft.monthGoal" :label="t('plan.review')" optional><Textarea v-model="draft.review" rows="3" maxlength="2000" /></Field>
  </FormDialog>
</template>

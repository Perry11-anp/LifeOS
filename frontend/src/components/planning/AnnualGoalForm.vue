<script setup lang="ts">
import { computed } from 'vue'
import { Checkbox } from '@/components/ui/checkbox'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { Select } from '@/components/ui/select'
import { t } from '@/i18n'
import type { Dream } from '@/planning'
import type { AnnualGoalDraft } from './goal-forms'

const draft = defineModel<AnnualGoalDraft>({ required: true })
const props = defineProps<{ dreams: Dream[]; error?: string }>()
const emit = defineEmits<{ submit: []; close: [] }>()

const measures = computed(() => [{ value: 'completion' as const, label: t('plan.byCompletion') }, { value: 'number' as const, label: t('plan.byNumber') }])
const dreamOptions = computed(() => [{ value: null, label: t('common.none') }, ...props.dreams.map(({ id, title }) => ({ value: id, label: title }))])
</script>

<template>
  <FormDialog open :title="t(draft.goal ? 'plan.editGoal' : 'plan.newGoal')" :submit-label="t('plan.saveGoal')" :error="error" @submit="emit('submit')" @close="emit('close')">
    <Field :label="t('plan.goalName')"><Input v-model="draft.title" maxlength="200" required autofocus /></Field>
    <Field :label="t('plan.measure')" group><SegmentedControl v-model="draft.measure" :label="t('plan.measure')" :options="measures" /></Field>
    <div v-if="draft.measure === 'number'" class="grid grid-cols-2 gap-3 md:grid-cols-3">
      <Field :label="t('plan.target')"><Input v-model="draft.target" type="number" min="0" step="any" required inputmode="decimal" /></Field>
      <Field :label="t('plan.unit')" :hint="t('plan.unitHint')"><Input v-model="draft.unit" maxlength="50" required /></Field>
      <Field :label="t('plan.achieved')" optional><Input v-model="draft.achieved" type="number" min="0" step="any" placeholder="0" inputmode="decimal" /></Field>
    </div>
    <Checkbox v-else-if="draft.goal" v-model="draft.completed" :label="t('plan.markDone')" />
    <Field :label="t('plan.criteria')" optional><Textarea v-model="draft.criteria" rows="2" maxlength="2000" /></Field>
    <div class="grid gap-3 md:grid-cols-2">
      <Field v-if="dreams.length" :label="t('plan.dream')" optional><Select v-model="draft.dreamId" :options="dreamOptions" /></Field>
      <Field :label="t('plan.priority')" optional><Input v-model="draft.priority" maxlength="50" /></Field>
    </div>
    <Field v-if="draft.goal" :label="t('plan.stage')" optional><Textarea v-model="draft.progress" rows="3" maxlength="2000" /></Field>
  </FormDialog>
</template>

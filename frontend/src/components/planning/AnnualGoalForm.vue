<script setup lang="ts">
import { computed, ref } from 'vue'
import { Checkbox } from '@/components/ui/checkbox'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { Select } from '@/components/ui/select'
import { useSaving } from '@/composables/records'
import { t } from '@/i18n'
import { saveAnnualGoal } from '@/planning'
import type { AnnualGoal, Dream } from '@/planning'

const props = defineProps<{ year: number; dreams: Dream[]; goal?: AnnualGoal; dreamId?: number }>()
const emit = defineEmits<{ saved: [goal: AnnualGoal]; close: [] }>()

const draft = ref({
  title: props.goal?.title ?? '',
  dreamId: props.goal?.dreamId ?? props.dreamId ?? null,
  criteria: props.goal?.criteria ?? '',
  priority: props.goal?.priority ?? '',
  unit: props.goal?.unit ?? '',
  target: props.goal?.target ?? '' as number | '',
  achieved: props.goal?.achieved ?? '' as number | '',
  progress: props.goal?.progress ?? '',
  completed: props.goal?.completed ?? false,
})
const measure = ref<'completion' | 'number'>(props.goal?.target != null ? 'number' : 'completion')
const measures = computed(() => [{ value: 'completion' as const, label: t('plan.byCompletion') }, { value: 'number' as const, label: t('plan.byNumber') }])
const dreamOptions = computed(() => [{ value: null, label: t('common.none') }, ...props.dreams.map(({ id, title }) => ({ value: id, label: title }))])
const { saving, formError, save } = useSaving()

function submit() {
  const { unit, target, achieved, completed, title, ...values } = draft.value
  const counted = measure.value === 'number'
  void save(async () => {
    if (counted && (!unit.trim() || !(Number(target) > 0))) throw new Error(t('plan.numberMissing'))
    emit('saved', await saveAnnualGoal({
      ...values, title: title.trim(), year: props.year, unit: counted ? unit.trim() : null, target: counted ? Number(target) : null,
      achieved: counted ? Number(achieved) : null, completed: !counted && completed,
    }, props.goal?.id))
  })
}
</script>

<template>
  <FormDialog open :title="t(goal ? 'plan.editGoal' : 'plan.newGoal')" :submit-label="t('plan.saveGoal')" :busy="saving" :error="formError" @submit="submit" @close="emit('close')">
    <Field :label="t('plan.goalName')"><Input v-model="draft.title" maxlength="200" required autofocus /></Field>
    <Field :label="t('plan.measure')" group><SegmentedControl v-model="measure" :label="t('plan.measure')" :options="measures" /></Field>
    <div v-if="measure === 'number'" class="grid grid-cols-2 gap-3 md:grid-cols-3">
      <Field :label="t('plan.target')"><Input v-model="draft.target" type="number" min="0" step="any" required inputmode="decimal" /></Field>
      <Field :label="t('plan.unit')" :hint="t('plan.unitHint')"><Input v-model="draft.unit" maxlength="50" required /></Field>
      <Field :label="t('plan.achieved')" optional><Input v-model="draft.achieved" type="number" min="0" step="any" placeholder="0" inputmode="decimal" /></Field>
    </div>
    <Checkbox v-else-if="goal" v-model="draft.completed" :label="t('plan.markDone')" />
    <Field :label="t('plan.criteria')" optional><Textarea v-model="draft.criteria" rows="2" maxlength="2000" /></Field>
    <div class="grid gap-3 md:grid-cols-2">
      <Field v-if="dreams.length" :label="t('plan.dream')" optional><Select v-model="draft.dreamId" :options="dreamOptions" /></Field>
      <Field :label="t('plan.priority')" optional><Input v-model="draft.priority" maxlength="50" /></Field>
    </div>
    <Field v-if="goal" :label="t('plan.stage')" optional><Textarea v-model="draft.progress" rows="3" maxlength="2000" /></Field>
  </FormDialog>
</template>

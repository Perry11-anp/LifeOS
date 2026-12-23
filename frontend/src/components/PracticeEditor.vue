<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Action } from '@/api'
import { Button } from '@/components/ui/button'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { useSaving } from '@/composables/records'
import { t } from '@/i18n'
import { formatYear, monthName } from '@/i18n/format'
import { createPlannedAction, patchPlannedAction, readPlanning } from '@/planning'
import type { PlanningData, Skill } from '@/planning'
import { scheduleShortcuts } from '@/shortcuts'
import PracticeResultFields from './PracticeResultFields.vue'
import { practiceResultDraft, practiceResultFrom } from './practice-form'

const props = defineProps<{
  /** Plans a practice, records one that happened, or corrects either. */
  mode: 'schedule' | 'record' | 'edit'
  skills: Skill[]
  skillId: number
  today: string
  action?: Action
  monthGoalId?: number
  year?: number
}>()
const emit = defineEmits<{ saved: [action: Action]; close: [] }>()

const draft = ref({
  title: props.action?.title ?? '',
  date: props.action?.date ?? props.today,
  skillId: props.action?.skillId ?? props.skillId,
  difficulty: props.action?.difficulty ?? '',
  method: props.action?.method ?? '',
  monthGoalId: props.action ? props.action.monthGoalId ?? null : props.monthGoalId ?? null,
})
const result = ref(practiceResultDraft(props.today))
const { saving, formError, save } = useSaving()
const title = computed(() => t(({ schedule: 'practice.plan', record: 'practice.record', edit: 'practice.edit' } as const)[props.mode]))

// ---------- The month goal it counts for, year by year ----------
const year = ref(props.action?.annualYear ?? props.year ?? Number(props.today.slice(0, 4)))
const planning = ref<PlanningData>()
const planningError = ref('')
const yearOptions = computed(() => [...new Set([...planning.value?.years ?? [], year.value])].sort().map((value) => ({ value, label: formatYear(value) })))
const monthGoalOptions = computed(() => [
  { value: null, label: t('common.none') },
  ...(planning.value?.monthGoals ?? []).map(({ id, month, title: name }) => ({ value: id, label: `${monthName(month)} · ${name}` })),
])

async function loadPlanning() {
  const wanted = year.value
  planningError.value = ''
  try {
    const loaded = await readPlanning(wanted)
    if (wanted === year.value) planning.value = loaded
  } catch (cause) {
    planningError.value = (cause as Error).message
  }
}
watch(year, loadPlanning, { immediate: true })

function chooseYear(value: number) {
  year.value = value
  draft.value.monthGoalId = null
}

function submit() {
  void save(async () => {
    const recorded = props.mode === 'record' ? practiceResultFrom(result.value) : undefined
    const values = { ...draft.value, title: draft.value.title.trim(), date: recorded?.practicedOn ?? draft.value.date }
    emit('saved', props.action
      ? await patchPlannedAction(props.action.id, values)
      : await createPlannedAction({ ...values, kind: 'practice', result: recorded }))
  })
}
</script>

<template>
  <FormDialog open :title="title" :submit-label="t('practice.savePractice')" :busy="saving" :error="formError" @submit="submit" @close="emit('close')">
    <Field :label="t('practice.name')"><Input v-model="draft.title" maxlength="200" required autofocus /></Field>
    <div class="grid gap-3 md:grid-cols-2">
      <Field v-if="skills.length > 1" :label="t('practice.skill')"><Select v-model="draft.skillId" :options="skills.map(({ id, name }) => ({ value: id, label: name }))" /></Field>
      <Field v-if="mode !== 'record' && action?.scheduled !== false" :label="t('action.date')"><DatePicker v-model="draft.date" required :shortcuts="scheduleShortcuts()" /></Field>
    </div>
    <PracticeResultFields v-if="mode === 'record'" v-model="result" />
    <Field :label="t('practice.difficulty')" optional><Input v-model="draft.difficulty" maxlength="200" /></Field>
    <Field :label="t('practice.method')" optional><Textarea v-model="draft.method" rows="3" maxlength="2000" /></Field>
    <div v-if="planningError" class="flex flex-wrap items-center gap-2" role="alert">
      <p class="text-destructive">{{ planningError }}</p><Button size="sm" icon="repeat" @click="loadPlanning">{{ t('common.retry') }}</Button>
    </div>
    <div v-else class="grid gap-3" :class="{ 'md:grid-cols-[1fr_2fr]': yearOptions.length > 1 }">
      <Field v-if="yearOptions.length > 1" :label="t('practice.goalYear')"><Select :model-value="year" :options="yearOptions" @update:model-value="chooseYear($event!)" /></Field>
      <Field :label="t('action.monthGoal')" optional><Select v-model="draft.monthGoalId" :options="monthGoalOptions" :disabled="planning?.year !== year" /></Field>
    </div>
  </FormDialog>
</template>

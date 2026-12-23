<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { t } from '@/i18n'
import { formatYear, monthName } from '@/i18n/format'
import { readPlanning } from '@/planning'
import type { PlanningData, Skill } from '@/planning'
import { scheduleShortcuts } from '@/shortcuts'
import PracticeResultFields from './PracticeResultFields.vue'
import type { PracticeDraft } from './practice-form'

const draft = defineModel<PracticeDraft>({ required: true })
defineProps<{ skills: Skill[]; error?: string }>()
const emit = defineEmits<{ submit: []; close: [] }>()

const title = computed(() => t(({ schedule: 'practice.plan', record: 'practice.record', edit: 'practice.edit' } as const)[draft.value.mode]))

// ---------- The month goal it counts for, year by year ----------
const planning = ref<PlanningData>()
const planningError = ref('')
const yearOptions = computed(() => [...new Set([...planning.value?.years ?? [], draft.value.year])].sort().map((value) => ({ value, label: formatYear(value) })))
const monthGoalOptions = computed(() => [
  { value: null, label: t('common.none') },
  ...(planning.value?.monthGoals ?? []).map(({ id, month, title: name }) => ({ value: id, label: `${monthName(month)} · ${name}` })),
])

async function loadPlanning() {
  const wanted = draft.value.year
  planningError.value = ''
  try {
    const loaded = await readPlanning(wanted)
    if (wanted === draft.value.year) planning.value = loaded
  } catch (cause) {
    planningError.value = (cause as Error).message
  }
}
watch(() => draft.value.year, loadPlanning, { immediate: true })

function chooseYear(value: number) {
  draft.value.year = value
  draft.value.monthGoalId = null
}
</script>

<template>
  <FormDialog open :title="title" :submit-label="t('practice.savePractice')" :error="error" @submit="emit('submit')" @close="emit('close')">
    <Field :label="t('practice.name')"><Input v-model="draft.title" maxlength="200" required autofocus /></Field>
    <div class="grid gap-3 md:grid-cols-2">
      <Field v-if="skills.length > 1" :label="t('practice.skill')"><Select v-model="draft.skillId" :options="skills.map(({ id, name }) => ({ value: id, label: name }))" /></Field>
      <Field v-if="draft.mode !== 'record' && draft.action?.scheduled !== false" :label="t('action.date')"><DatePicker v-model="draft.date" required :shortcuts="scheduleShortcuts()" /></Field>
    </div>
    <PracticeResultFields v-if="draft.mode === 'record'" v-model="draft.result" />
    <Field :label="t('practice.difficulty')" optional><Input v-model="draft.difficulty" maxlength="200" /></Field>
    <Field :label="t('practice.method')" optional><Textarea v-model="draft.method" rows="3" maxlength="2000" /></Field>
    <div v-if="planningError" class="flex flex-wrap items-center gap-2" role="alert">
      <p class="text-destructive">{{ planningError }}</p><Button size="sm" icon="repeat" @click="loadPlanning">{{ t('common.retry') }}</Button>
    </div>
    <div v-else class="grid gap-3" :class="{ 'md:grid-cols-[1fr_2fr]': yearOptions.length > 1 }">
      <Field v-if="yearOptions.length > 1" :label="t('practice.goalYear')"><Select :model-value="draft.year" :options="yearOptions" @update:model-value="chooseYear($event!)" /></Field>
      <Field :label="t('action.monthGoal')" optional><Select v-model="draft.monthGoalId" :options="monthGoalOptions" :disabled="planning?.year !== draft.year" /></Field>
    </div>
  </FormDialog>
</template>

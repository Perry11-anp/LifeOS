<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { actionLinkOptions, actionSourceKinds } from '@/api'
import type { Action } from '@/api'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import type { SelectOption } from '@/components/ui/select'
import { t } from '@/i18n'
import { scheduleShortcuts } from '@/shortcuts'
import { actionDraft } from './action-form'
import type { ActionDraft } from './action-form'

const draft = defineModel<ActionDraft>({ required: true })
const props = defineProps<{ action: Action; canEditSource?: boolean; error?: string }>()
const emit = defineEmits<{ submit: []; close: [] }>()

const isPractice = props.action.kind === 'practice'
const isContact = props.action.kind === 'contact'
const canLink = props.canEditSource && !(isContact && props.action.completed)
const choices = ref<Awaited<ReturnType<typeof actionLinkOptions>>>()
const loadError = ref('')

const sourceOptions = computed<SelectOption<string>[]>(() => [
  // A plan action whose month goal is gone keeps saying so until another source is chosen.
  ...(actionDraft(props.action).source ? [] : [{ value: '', label: t('action.unlinkedPlan'), disabled: true }]),
  { value: 'temporary', label: t('action.noSource') },
  ...actionSourceKinds.flatMap((kind) => (choices.value?.sources[kind] ?? []).map((option) => ({
    value: `${kind}:${option.id}`,
    label: option.label,
    group: t(`action.source.${kind}`),
    disabled: Boolean(option.actionId && option.actionId !== props.action.id) || (kind === 'contact' && props.action.completed),
  }))),
])
const skillOptions = computed(() => (choices.value?.skills ?? []).map(({ id, name }) => ({ value: id, label: name })))
const monthGoalOptions = computed(() => [
  { value: null, label: t('common.none') },
  ...(choices.value?.sources.plan ?? []).map(({ id, label }) => ({ value: id, label })),
])

onMounted(async () => {
  if (!canLink) return
  try {
    choices.value = await actionLinkOptions()
  } catch (cause) {
    loadError.value = (cause as Error).message
  }
})
</script>

<template>
  <FormDialog
    open :title="t('action.edit')" :submit-label="t('action.save')" :submit-disabled="!draft.title.trim()" :error="error || loadError"
    @submit="emit('submit')" @close="emit('close')"
  >
    <!-- The name of a follow-up comes from its contact. -->
    <Field :label="t('action.name')"><Input v-model="draft.title" maxlength="200" required :disabled="isContact" /></Field>
    <Field :label="t('action.date')"><DatePicker v-model="draft.date" required :shortcuts="scheduleShortcuts()" /></Field>
    <template v-if="canLink && isPractice">
      <Field :label="t('action.skill')"><Select v-model="draft.skillId" :options="skillOptions" required :disabled="!choices" /></Field>
      <Field :label="t('action.monthGoal')" optional><Select v-model="draft.monthGoalId" :options="monthGoalOptions" :disabled="!choices" /></Field>
    </template>
    <Field v-else-if="canLink" :label="t('action.sourceLabel')"><Select v-model="draft.source" :options="sourceOptions" :disabled="!choices" /></Field>
  </FormDialog>
</template>

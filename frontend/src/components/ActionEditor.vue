<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { actionLinkOptions, actionSourceKinds, currentActionLink, saveActionLink, updateAction } from '@/api'
import type { Action, ActionSourceKind } from '@/api'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import type { SelectOption } from '@/components/ui/select'
import { t } from '@/i18n'
import { patchPlannedAction } from '@/planning'
import { scheduleShortcuts } from '@/shortcuts'

const props = defineProps<{ action: Action; canEditSource?: boolean }>()
const emit = defineEmits<{ updated: [action: Action]; close: [] }>()

const isPractice = props.action.kind === 'practice'
const isContact = props.action.kind === 'contact'
const canLink = props.canEditSource && !(isContact && props.action.completed)
const linked = currentActionLink(props.action)
const currentSource = !linked ? '' : linked.kind === 'temporary' ? 'temporary' : `${linked.kind}:${linked.sourceId}`

const title = ref(props.action.title)
const date = ref(props.action.date)
const source = ref(currentSource)
const skillId = ref(props.action.skillId ?? 0)
const monthGoalId = ref(props.action.monthGoalId ?? null)
const choices = ref<Awaited<ReturnType<typeof actionLinkOptions>>>()
const saving = ref(false)
const error = ref('')

const sourceOptions = computed<SelectOption<string>[]>(() => [
  // A plan action whose month goal is gone keeps saying so until another source is chosen.
  ...(currentSource ? [] : [{ value: '', label: t('action.unlinkedPlan'), disabled: true }]),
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
    error.value = (cause as Error).message
  }
})

// Name and date are one record, the link another. Only what changed is sent, so trying again after a failure finishes
// the rest.
async function submit() {
  saving.value = true
  error.value = ''
  try {
    const name = title.value.trim()
    if (name !== props.action.title || date.value !== props.action.date) {
      emit('updated', await updateAction(props.action.id, {
        ...(name !== props.action.title && { title: name }),
        ...(date.value !== props.action.date && { date: date.value }),
      }))
    }
    if (isPractice) {
      if (skillId.value !== props.action.skillId || monthGoalId.value !== (props.action.monthGoalId ?? null)) {
        emit('updated', await patchPlannedAction(props.action.id, { skillId: skillId.value, monthGoalId: monthGoalId.value }))
      }
    } else if (source.value !== currentSource) {
      const [kind, id] = source.value.split(':')
      emit('updated', await saveActionLink(props.action.id, kind === 'temporary'
        ? { kind: 'temporary' }
        : { kind: kind as ActionSourceKind, sourceId: Number(id) }, linked))
    }
    emit('close')
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <FormDialog
    open :title="t('action.edit')" :submit-label="t('action.save')" :submit-disabled="!title.trim()" :busy="saving" :error="error"
    @submit="submit" @close="emit('close')"
  >
    <!-- The name of a follow-up comes from its contact. -->
    <Field :label="t('action.name')"><Input v-model="title" maxlength="200" required :disabled="isContact" /></Field>
    <Field :label="t('action.date')"><DatePicker v-model="date" required :shortcuts="scheduleShortcuts()" /></Field>
    <template v-if="canLink && isPractice">
      <Field :label="t('action.skill')"><Select v-model="skillId" :options="skillOptions" required :disabled="!choices" /></Field>
      <Field :label="t('action.monthGoal')" optional><Select v-model="monthGoalId" :options="monthGoalOptions" :disabled="!choices" /></Field>
    </template>
    <Field v-else-if="canLink" :label="t('action.sourceLabel')"><Select v-model="source" :options="sourceOptions" :disabled="!choices" /></Field>
  </FormDialog>
</template>

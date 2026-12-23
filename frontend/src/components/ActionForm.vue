<script setup lang="ts">
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import type { useForm } from '@/composables/records'
import { t } from '@/i18n'
import { scheduleShortcuts } from '@/shortcuts'

const props = defineProps<{
  /** Opened by the page with the day it suggests. */
  form: ReturnType<typeof useForm<{ title: string; date: string }>>
  title: string
  save: (title: string, date: string) => Promise<unknown>
}>()

function submit() {
  const { title, date } = props.form.draft!
  void props.form.send(() => props.save(title.trim(), date))
}
</script>

<!-- Plans a new to-do from the page it belongs to. -->
<template>
  <FormDialog :open="Boolean(form.draft)" :title="title" :submit-label="t('action.save')" :error="form.error" @submit="submit" @close="form.close()">
    <template v-if="form.draft">
      <Field :label="t('action.name')"><Input v-model="form.draft.title" maxlength="200" required autofocus /></Field>
      <Field :label="t('action.date')"><DatePicker v-model="form.draft.date" required :shortcuts="scheduleShortcuts()" /></Field>
    </template>
  </FormDialog>
</template>

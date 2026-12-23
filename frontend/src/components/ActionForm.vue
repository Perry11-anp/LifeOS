<script setup lang="ts">
import { ref, watch } from 'vue'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { useSaving } from '@/composables/records'
import { t } from '@/i18n'
import { scheduleShortcuts } from '@/shortcuts'

const props = defineProps<{ title: string; date: string; save: (title: string, date: string) => Promise<unknown> }>()
const open = defineModel<boolean>('open', { required: true })
const draft = ref({ title: '', date: '' })
const { saving, formError, save: submitting } = useSaving()
watch(open, () => {
  draft.value = { title: '', date: props.date }
  formError.value = ''
})

function submit() {
  void submitting(async () => {
    await props.save(draft.value.title.trim(), draft.value.date)
    open.value = false
  })
}
</script>

<!-- Plans a new to-do from the page it belongs to. -->
<template>
  <FormDialog :open="open" :title="title" :submit-label="t('action.save')" :busy="saving" :error="formError" @submit="submit" @close="open = false">
    <Field :label="t('action.name')"><Input v-model="draft.title" maxlength="200" required autofocus /></Field>
    <Field :label="t('action.date')"><DatePicker v-model="draft.date" required :shortcuts="scheduleShortcuts()" /></Field>
  </FormDialog>
</template>

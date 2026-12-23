<script setup lang="ts">
import { DatePicker } from '@/components/ui/date-picker'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { t } from '@/i18n'
import { recordShortcuts } from '@/shortcuts'
import { practiceMinutesLimit } from './practice-form'
import type { PracticeResultDraft } from './practice-form'

const model = defineModel<PracticeResultDraft>({ required: true })
// The date starts as the practice day, so a result form starts in the minutes field.
defineProps<{ autofocusMinutes?: boolean }>()
</script>

<template>
  <div class="grid gap-3 md:grid-cols-2">
    <Field :label="t('practice.minutes')">
      <Input v-model="model.minutes" type="number" min="1" :max="practiceMinutesLimit" step="1" required inputmode="numeric" :autofocus="autofocusMinutes || undefined" />
    </Field>
    <Field :label="t('practice.practicedOn')"><DatePicker v-model="model.practicedOn" required :shortcuts="recordShortcuts()" /></Field>
    <Field :label="t('practice.feedback')" optional class="md:col-span-2"><Textarea v-model="model.feedback" rows="3" maxlength="2000" /></Field>
    <Field :label="t('practice.nextStep')" optional class="md:col-span-2"><Textarea v-model="model.nextStep" rows="2" maxlength="2000" /></Field>
  </div>
</template>

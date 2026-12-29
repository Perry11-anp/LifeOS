<script setup lang="ts">
import { ref } from 'vue'
import { readTodayActions } from '@/api'
import { Button } from '@/components/ui/button'
import { DatePicker } from '@/components/ui/date-picker'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { toast } from '@/components/ui/toast'
import { t } from '@/i18n'
import { today } from '@/i18n/format'
import type { JournalValues } from '@/journal'
import { recordShortcuts } from '@/shortcuts'

const model = defineModel<JournalValues>({ required: true })
defineProps<{
  /** What the day before looked forward to. */
  previousHope?: string
  /** The chosen day has another entry already. */
  taken?: boolean
  /** This text can join that entry. */
  canMerge?: boolean
}>()
const emit = defineEmits<{ merge: [] }>()

const bringing = ref(false)

/** Adds what is ticked in the plan of that day to the wins, one to a line, leaving out what stands there already. */
async function bringIn() {
  const values = model.value
  bringing.value = true
  try {
    const { actions, healthActivities = [] } = await readTodayActions(values.date)
    const done = [
      ...actions.filter(({ completed }) => completed).map(({ title }) => title),
      ...healthActivities.filter(({ minutes }) => minutes !== null).map(({ name }) => name),
    ]
    const written = values.wins.split('\n').map((line) => line.trim())
    const added = [...new Set(done)].filter((title) => !written.includes(title))
    if (added.length) values.wins = [values.wins.trimEnd(), ...added].filter(Boolean).join('\n')
    else toast(t(done.length ? 'journal.alreadyIn' : 'journal.nothingDone'))
  } catch (cause) {
    toast((cause as Error).message, { error: true })
  } finally {
    bringing.value = false
  }
}
</script>

<template>
  <Field :label="t('journal.date')">
    <DatePicker v-model="model.date" required :max="today()" :shortcuts="recordShortcuts()" />
    <div v-if="taken" class="flex flex-wrap items-center gap-x-2 text-caption text-destructive" role="alert">
      <p>{{ t('journal.taken') }}</p>
      <Button v-if="canMerge" size="sm" @click="emit('merge')">{{ t('journal.merge') }}</Button>
    </div>
  </Field>
  <div v-if="previousHope" class="grid rounded-control bg-primary-soft p-2">
    <p class="text-caption text-muted-foreground">{{ t('journal.previousHope') }}</p>
    <p class="whitespace-pre-wrap">{{ previousHope }}</p>
  </div>
  <Field :label="t('journal.feeling')" :hint="t('journal.feelingHint')"><Input v-model="model.feeling" maxlength="200" autofocus /></Field>
  <Field :label="t('journal.wins')" :hint="t('journal.winsHint')">
    <Textarea v-model="model.wins" rows="3" maxlength="2000" />
    <div><Button size="sm" icon="done" :loading="bringing" @click="bringIn">{{ t('journal.bringIn') }}</Button></div>
  </Field>
  <Field :label="t('journal.event')" :hint="t('journal.eventHint')"><Textarea v-model="model.event" rows="2" maxlength="2000" /></Field>
  <Field :label="t('journal.emotion')"><Textarea v-model="model.emotion" rows="1" maxlength="2000" /></Field>
  <Field :label="t('journal.need')" :hint="t('journal.needHint')"><Textarea v-model="model.need" rows="1" maxlength="2000" /></Field>
  <Field :label="t('journal.hope')" :hint="t('journal.hopeHint')"><Textarea v-model="model.hope" rows="1" maxlength="2000" /></Field>
  <Field :label="t('journal.other')" :hint="t('journal.otherHint')"><Textarea v-model="model.other" class="max-h-none min-h-20" rows="5" maxlength="8000" /></Field>
</template>

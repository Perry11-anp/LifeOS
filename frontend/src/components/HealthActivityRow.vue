<script setup lang="ts">
import { computed, ref } from 'vue'
import { Checkbox } from '@/components/ui/checkbox'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import type { MenuItem } from '@/components/ui/dropdown-menu'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Row, RowActions } from '@/components/ui/row'
import { toast } from '@/components/ui/toast'
import { confirmDelete } from '@/composables/delete'
import { activityLink, deleteOccurrence, saveOccurrence } from '@/health'
import type { HealthActivity } from '@/health'
import { t } from '@/i18n'
import { formatDate, formatMinutes } from '@/i18n/format'
import { recordShortcuts, scheduleShortcuts } from '@/shortcuts'
import HomeSourceLink from './HomeSourceLink.vue'
import DatePopover from './DatePopover.vue'

const props = defineProps<{
  activity: HealthActivity
  showLink?: boolean
  current?: boolean
  returnToPlan?: boolean
  planDate?: string
  // As a prop, so undoing from a toast still reaches the page after the row has moved to another day.
  onUpdated?: (activity: HealthActivity) => void
}>()

const recording = ref(false)
const rescheduling = ref<HTMLElement>()
const date = ref('')
const minutes = ref<number | string>('')
const error = ref('')
const saving = ref(false)
const done = computed(() => props.activity.minutes !== null)

const items = computed<MenuItem[]>(() => [
  ...(done.value ? [{ label: t('health.correctResult'), icon: 'result' as const, run: record }] : []),
  { label: t('action.reschedule'), icon: 'reschedule', run: (button) => { rescheduling.value = button } },
  { label: t(done.value ? 'health.deleteResult' : 'health.deleteOccurrence'), icon: 'trash', destructive: true, run: (button) => void remove(button) },
])

function record() {
  date.value = props.activity.performedOn ?? props.activity.date
  minutes.value = props.activity.minutes ?? ''
  error.value = ''
  recording.value = true
}

async function submit() {
  saving.value = true
  error.value = ''
  try {
    props.onUpdated?.(await saveOccurrence(props.activity, { performedOn: date.value, minutes: Number(minutes.value) }))
    recording.value = false
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    saving.value = false
  }
}

async function reschedule(to: string) {
  const { activity, onUpdated: notify } = props
  const move = async (day: string) => notify?.(await saveOccurrence(activity, { date: day }))
  const failed = (cause: Error) => toast(cause.message, { error: true })
  saving.value = true
  await move(to).then(() => toast(t('action.rescheduled', { date: formatDate(to) }), {
    action: { label: t('common.undo'), run: () => void move(activity.date).catch(failed) },
  }), failed)
  saving.value = false
}

async function remove(anchor: HTMLElement) {
  const { activity, onUpdated: notify } = props
  let updated: HealthActivity | undefined
  const removed = await confirmDelete({
    name: t(done.value ? 'health.resultOf' : 'health.occurrenceOf', { name: activity.name, date: formatDate(activity.date) }),
    description: t(done.value ? 'health.deleteResultNote' : 'health.deleteOccurrenceNote'),
    anchor,
    remove: async () => { updated = await deleteOccurrence(activity, done.value ? 'delete-result' : 'delete-occurrence') },
  })
  if (removed && updated) notify?.(updated)
}
</script>

<template>
  <Row :title="activity.name" :done="done" :current="current">
    <!-- Ticking it asks how long it took, like a practice. -->
    <template #leading>
      <Checkbox :model-value="done" :aria-label="t(done ? 'action.completed' : 'action.complete', { title: activity.name })" :disabled="done || saving" @click.prevent="record" />
    </template>
    <template #meta>
      <HomeSourceLink
        v-if="showLink" :id="returnToPlan ? `daily-source-health-${activity.scheduleId}-${activity.originalDate}` : undefined"
        :label="t('nav.health')" :to="activityLink(activity)" :plan-date="planDate"
      />
      <span v-if="activity.minutes !== null">{{ t('health.doneFor', { time: formatMinutes(activity.minutes) }) }}</span>
      <span v-if="activity.originalDate !== activity.date">{{ t('health.plannedFor', { date: formatDate(activity.originalDate) }) }}</span>
    </template>
    <template #actions>
      <RowActions :name="activity.name" :items="items" :disabled="saving" />
      <DatePopover v-model:anchor="rescheduling" :label="t('action.reschedule')" :shortcuts="scheduleShortcuts()" :date="activity.date" @pick="reschedule" />
      <FormDialog
        :open="recording" :title="t(done ? 'health.correctResult' : 'health.completeExercise')" :submit-label="t('health.saveResult')" :busy="saving" :error="error"
        @submit="submit" @close="recording = false"
      >
        <p class="text-muted-foreground">{{ activity.name }}</p>
        <Field :label="t('health.minutes')"><Input v-model="minutes" type="number" min="1" max="1440" step="1" required autofocus inputmode="numeric" /></Field>
        <Field :label="t('health.performedOn')"><DatePicker v-model="date" required :shortcuts="recordShortcuts()" /></Field>
      </FormDialog>
    </template>
  </Row>
</template>

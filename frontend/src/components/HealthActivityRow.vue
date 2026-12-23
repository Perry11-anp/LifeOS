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
import { useForm } from '@/composables/records'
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
  /** Shows the activity as it becomes and saves that behind it. The page does it, so undoing from a toast still works when the row has left. */
  change: (work: () => Promise<unknown>, after: HealthActivity) => Promise<unknown>
}>()

const form = useForm<{ date: string; minutes: number | '' }>()
const rescheduling = ref<HTMLElement>()
const done = computed(() => props.activity.minutes !== null)

const items = computed<MenuItem[]>(() => [
  ...(done.value ? [{ label: t('health.correctResult'), icon: 'result' as const, run: record }] : []),
  { label: t('action.reschedule'), icon: 'reschedule', run: (button) => { rescheduling.value = button } },
  { label: t(done.value ? 'health.deleteResult' : 'health.deleteOccurrence'), icon: 'trash', destructive: true, run: (button) => void remove(button) },
])

function record() {
  const { performedOn, date, minutes } = props.activity
  form.open({ date: performedOn ?? date, minutes: minutes ?? '' })
}

function submit() {
  const { activity, change } = props
  const { date: performedOn, minutes: entered } = form.draft!
  const minutes = Number(entered)
  void form.send(() => change(() => saveOccurrence(activity, { performedOn, minutes }), { ...activity, performedOn, minutes }))
}

function reschedule(date: string) {
  const { activity, change } = props
  const move = (to: string) => change(() => saveOccurrence(activity, { date: to }), { ...activity, date: to })
    .catch((cause: Error) => toast(cause.message, { error: true }))
  toast(t('action.rescheduled', { date: formatDate(date) }), { action: { label: t('common.undo'), run: () => void move(activity.date) } })
  void move(date)
}

async function remove(anchor: HTMLElement) {
  const { activity, change } = props
  const removed = await confirmDelete({
    name: t(done.value ? 'health.resultOf' : 'health.occurrenceOf', { name: activity.name, date: formatDate(activity.date) }),
    description: t(done.value ? 'health.deleteResultNote' : 'health.deleteOccurrenceNote'),
    anchor,
    remove: () => deleteOccurrence(activity, done.value ? 'delete-result' : 'delete-occurrence'),
  })
  if (removed) await change(async () => undefined, done.value ? { ...activity, performedOn: null, minutes: null } : { ...activity, cancelled: true })
}
</script>

<template>
  <Row :title="activity.name" :done="done" :current="current">
    <!-- Ticking it asks how long it took, like a practice. -->
    <template #leading>
      <Checkbox :model-value="done" :aria-label="t(done ? 'action.completed' : 'action.complete', { title: activity.name })" :disabled="done" @click.prevent="record" />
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
      <RowActions :name="activity.name" :items="items" />
      <DatePopover v-model:anchor="rescheduling" :label="t('action.reschedule')" :shortcuts="scheduleShortcuts()" :date="activity.date" @pick="reschedule" />
      <FormDialog
        :open="Boolean(form.draft)" :title="t(done ? 'health.correctResult' : 'health.completeExercise')" :submit-label="t('health.saveResult')" :error="form.error"
        @submit="submit" @close="form.close()"
      >
        <template v-if="form.draft">
          <p class="text-muted-foreground">{{ activity.name }}</p>
          <Field :label="t('health.minutes')"><Input v-model="form.draft.minutes" type="number" min="1" max="1440" step="1" required autofocus inputmode="numeric" /></Field>
          <Field :label="t('health.performedOn')"><DatePicker v-model="form.draft.date" required :shortcuts="recordShortcuts()" /></Field>
        </template>
      </FormDialog>
    </template>
  </Row>
</template>

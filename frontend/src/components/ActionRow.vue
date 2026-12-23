<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { currentActionLink, saveActionLink, updateAction } from '@/api'
import type { Action, PracticeResult } from '@/api'
import { Checkbox } from '@/components/ui/checkbox'
import type { MenuItem } from '@/components/ui/dropdown-menu'
import { Row, RowActions } from '@/components/ui/row'
import { toast } from '@/components/ui/toast'
import { confirmDelete } from '@/composables/delete'
import { t } from '@/i18n'
import { formatDate, formatMinutes, today } from '@/i18n/format'
import { lazyComponent } from '@/lazy'
import { actionDetailLink, patchPlannedAction } from '@/planning'
import { scheduleShortcuts } from '@/shortcuts'
import DatePopover from './DatePopover.vue'
import HomeSourceLink from './HomeSourceLink.vue'
import PracticeResultForm from './PracticeResultForm.vue'

const ActionEditor = lazyComponent(() => import('./ActionEditor.vue'))

const props = defineProps<{
  action: Action
  hideSource?: boolean
  showDate?: boolean
  canEditSource?: boolean
  canUnlink?: boolean
  returnToPlan?: boolean
  planDate?: string
  /** Shown while its save is on the way, without actions. */
  adding?: boolean
  current?: boolean
  /** Shows what was done in a log, without the box to tick. */
  record?: boolean
  /** The page edits it in a form of its own. */
  onEdit?: () => void
  // Listeners as props: undoing from a toast still reaches the page after the row itself has left the list.
  onUpdated?: (action: Action) => void
  onDeleted?: (id: number) => void
}>()

const editing = ref(false)
const recording = ref(false)
const rescheduling = ref<HTMLElement>()
const pending = ref(false)
const error = ref('')
// The completion just clicked, shown until the page passes the action in again; a page that reads all its data again
// does that only once its read is back.
const completing = ref<boolean>()
const completed = computed(() => completing.value ?? props.action.completed)
watch(() => props.action, () => { completing.value = undefined })

const isPractice = computed(() => props.action.kind === 'practice')
const source = computed(() => t(`action.source.${props.action.kind ?? 'temporary'}`))
const shownDate = computed(() => props.action.result?.practicedOn ?? props.action.date)
const detailLink = computed(() => props.hideSource ? undefined : actionDetailLink(props.action))
const completionLabel = computed(() => {
  const { title } = props.action
  if (!completed.value) return t('action.complete', { title })
  return t(isPractice.value ? 'action.completed' : 'action.reopen', { title })
})

const items = computed<MenuItem[]>(() => [
  ...(isPractice.value && props.action.completed
    ? [{ label: t('practice.correctResult'), icon: 'result' as const, run: () => { recording.value = true } }] : []),
  // What was recorded without being planned has no day in the daily plan to move.
  ...(props.action.scheduled === false ? [] : [{
    label: t('action.reschedule'), icon: 'reschedule' as const, run: (button: HTMLElement) => { rescheduling.value = button },
  }]),
  { label: t('action.editShort'), icon: 'edit', run: () => props.onEdit ? props.onEdit() : editing.value = true },
  ...(props.canUnlink ? [{ label: t('action.unlink'), icon: 'unlink' as const, run: () => void unlink() }] : []),
  { label: t('common.delete'), icon: 'trash', destructive: true, run: (button) => void remove(button) },
])

// Runs a save and says why in the row when it fails.
async function save<T>(work: () => Promise<T>) {
  if (pending.value) return
  pending.value = true
  error.value = ''
  try {
    return await work()
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    pending.value = false
  }
}

// The box changes when clicked and the save follows; if that fails, the box goes back.
async function toggle(event: MouseEvent) {
  if (pending.value || isPractice.value) {
    event.preventDefault()
    if (!pending.value) recording.value = true
    return
  }
  const before = props.action
  completing.value = !before.completed
  const saving = save(async () => {
    await updateAction(before.id, { completed: !before.completed })
    return true
  })
  props.onUpdated?.({ ...before, completed: !before.completed })
  if (await saving) return
  completing.value = undefined
  props.onUpdated?.({ ...props.action, completed: before.completed })
}

async function reschedule(date: string) {
  const { id, date: before } = props.action
  const notify = props.onUpdated
  const updated = await save(() => updateAction(id, { date }))
  if (!updated) return
  notify?.(updated)
  toast(t('action.rescheduled', { date: formatDate(date) }), {
    action: { label: t('common.undo'), run: () => void updateAction(id, { date: before }).then(notify, failed) },
  })
}

async function unlink() {
  const { id, monthGoalId } = props.action
  const link = currentActionLink(props.action)
  const notify = props.onUpdated
  // A practice keeps its skill and only leaves the month goal.
  const setLinked = (linked: boolean) => !link
    ? patchPlannedAction(id, { monthGoalId: linked ? monthGoalId : null })
    : linked ? saveActionLink(id, link, { kind: 'temporary' }) : saveActionLink(id, { kind: 'temporary' }, link)
  const updated = await save(() => setLinked(false))
  if (!updated) return
  notify?.(updated)
  toast(t('action.unlinked', { title: updated.title }), {
    action: { label: t('common.undo'), run: () => void setLinked(true).then(notify, failed) },
  })
}

function failed(cause: Error) {
  toast(cause.message, { error: true })
}

async function remove(anchor: HTMLElement) {
  const { id, title, kind = 'temporary' } = props.action
  const notify = props.onDeleted
  const description = kind === 'temporary' ? undefined : t(`action.deleteNote.${kind}`)
  if (await confirmDelete({ name: title, description, anchor, record: { resource: 'actions', id } })) notify?.(id)
}

async function saveResult(result: PracticeResult) {
  const updated = await patchPlannedAction(props.action.id, { result })
  recording.value = false
  props.onUpdated?.(updated)
}
</script>

<template>
  <Row :title="action.title" :done="completed && !record" :current="current">
    <template v-if="!record" #leading>
      <Checkbox
        :model-value="completed" :aria-label="completionLabel" :aria-disabled="pending || undefined"
        :disabled="adding || (isPractice && action.completed)" @click="toggle"
      />
    </template>
    <template #meta>
      <HomeSourceLink
        v-if="detailLink" :id="returnToPlan ? `daily-source-action-${action.id}` : undefined" :label="source" :to="detailLink" :plan-date="planDate"
      />
      <span v-else-if="!hideSource">{{ source }}</span>
      <span v-if="adding">{{ t('action.adding') }}</span>
      <span v-if="action.result">{{ formatMinutes(action.result.minutes) }}</span>
      <time v-if="showDate" :datetime="shownDate">{{ formatDate(shownDate) }}</time>
    </template>
    <template v-if="!adding" #actions>
      <RowActions :name="action.title" :items="items" :disabled="pending" />
      <DatePopover v-model:anchor="rescheduling" :label="t('action.reschedule')" :shortcuts="scheduleShortcuts()" :date="action.date" @pick="reschedule" />
      <ActionEditor v-if="editing" :action="action" :can-edit-source="canEditSource" @updated="onUpdated?.($event)" @close="editing = false" />
      <PracticeResultForm
        v-if="recording" :name="action.title" :date="action.date > today() ? today() : action.date" :result="action.result" :save="saveResult"
        @cancel="recording = false"
      />
    </template>
    <template v-if="error || $slots.default" #default>
      <slot />
      <p v-if="error" class="text-caption text-destructive" role="alert">{{ error }}</p>
    </template>
  </Row>
</template>

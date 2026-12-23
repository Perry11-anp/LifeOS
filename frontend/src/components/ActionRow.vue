<script setup lang="ts">
import { computed, ref } from 'vue'
import { currentActionLink, relinked, saveActionLink, updateAction } from '@/api'
import type { Action } from '@/api'
import { Checkbox } from '@/components/ui/checkbox'
import type { MenuItem } from '@/components/ui/dropdown-menu'
import { Row, RowActions } from '@/components/ui/row'
import { toast } from '@/components/ui/toast'
import { confirmDelete } from '@/composables/delete'
import { drop, put, useForm } from '@/composables/records'
import type { Records } from '@/composables/records'
import { t } from '@/i18n'
import { formatDate, formatMinutes, today } from '@/i18n/format'
import { lazyComponent } from '@/lazy'
import { actionDetailLink, savePlannedAction } from '@/planning'
import { scheduleShortcuts } from '@/shortcuts'
import { actionDraft, editedAction } from './action-form'
import type { ActionDraft } from './action-form'
import DatePopover from './DatePopover.vue'
import HomeSourceLink from './HomeSourceLink.vue'
import { practiceResultDraft, practiceResultFrom } from './practice-form'
import type { PracticeResultDraft } from './practice-form'
import PracticeResultForm from './PracticeResultForm.vue'

const ActionEditor = lazyComponent(() => import('./ActionEditor.vue'))

const props = defineProps<{
  action: Action
  /** The data of the page it stands on. It is told here of every change, so undoing from a toast still works when the row has left. */
  records: Records<{ actions: Action[] }>
  hideSource?: boolean
  showDate?: boolean
  canEditSource?: boolean
  canUnlink?: boolean
  returnToPlan?: boolean
  planDate?: string
  current?: boolean
  /** Shows what was done in a log, without the box to tick. */
  record?: boolean
  /** The page edits it in a form of its own. */
  onEdit?: () => void
}>()

const editor = useForm<ActionDraft>()
const resultForm = useForm<PracticeResultDraft>()
const rescheduling = ref<HTMLElement>()

const isPractice = computed(() => props.action.kind === 'practice')
const source = computed(() => t(`action.source.${props.action.kind ?? 'temporary'}`))
const shownDate = computed(() => props.action.result?.practicedOn ?? props.action.date)
const detailLink = computed(() => props.hideSource ? undefined : actionDetailLink(props.action))
const completionLabel = computed(() => {
  const { title, completed } = props.action
  if (!completed) return t('action.complete', { title })
  return t(isPractice.value ? 'action.completed' : 'action.reopen', { title })
})

const items = computed<MenuItem[]>(() => [
  ...(isPractice.value && props.action.completed
    ? [{ label: t('practice.correctResult'), icon: 'result' as const, run: openResult }] : []),
  // What was recorded without being planned has no day in the daily plan to move.
  ...(props.action.scheduled === false ? [] : [{
    label: t('action.reschedule'), icon: 'reschedule' as const, run: (button: HTMLElement) => { rescheduling.value = button },
  }]),
  { label: t('action.editShort'), icon: 'edit', run: () => props.onEdit ? props.onEdit() : editor.open(actionDraft(props.action)) },
  ...(props.canUnlink ? [{ label: t('action.unlink'), icon: 'unlink' as const, run: unlink }] : []),
  { label: t('common.delete'), icon: 'trash', destructive: true, run: (button) => void remove(button) },
])

/** Shows the action as it becomes and saves that behind it. */
function change(work: () => Promise<unknown>, after: Pick<Action, 'id'> & Partial<Action>) {
  return props.records.change(work, ({ actions }) => put(actions, after))
}

function toggle(event: MouseEvent) {
  const { id, completed } = props.action
  if (isPractice.value) {
    event.preventDefault()
    openResult()
  } else void change(() => updateAction(id, { completed: !completed }), { id, completed: !completed })
}

function reschedule(date: string) {
  const { action } = props
  const move = (to: string) => change(() => updateAction(action.id, { date: to }), { ...action, date: to })
  toast(t('action.rescheduled', { date: formatDate(date) }), { action: { label: t('common.undo'), run: () => void move(action.date) } })
  void move(date)
}

function unlink() {
  const { action } = props
  const { id, monthGoalId } = action
  const link = currentActionLink(action)
  // A practice keeps its skill and only leaves the month goal.
  const setLinked = (linked: boolean) => !link
    ? savePlannedAction({ monthGoalId: linked ? monthGoalId : null }, id)
    : linked ? saveActionLink(id, link, { kind: 'temporary' }) : saveActionLink(id, { kind: 'temporary' }, link)
  toast(t('action.unlinked', { title: action.title }), { action: { label: t('common.undo'), run: () => void change(() => setLinked(true), action) } })
  void change(() => setLinked(false), link ? relinked(action, { kind: 'temporary' }) : { id, monthGoalId: null })
}

async function remove(anchor: HTMLElement) {
  const { id, title, kind = 'temporary' } = props.action
  const description = kind === 'temporary' ? undefined : t(`action.deleteNote.${kind}`)
  if (await confirmDelete({ name: title, description, anchor, record: { resource: 'actions', id } })) await props.records.load(({ actions }) => drop(actions, id))
}

function submitEdit() {
  const { after, save } = editedAction(props.action, editor.draft!)
  void editor.send(() => props.records.apply(save, ({ actions }) => put(actions, after)))
}

function openResult() {
  const { date, result } = props.action
  resultForm.open(practiceResultDraft(date > today() ? today() : date, result))
}

function submitResult() {
  const { id } = props.action
  const result = practiceResultFrom(resultForm.draft!)
  void resultForm.send(() => props.records.apply(() => savePlannedAction({ result }, id), ({ actions }) => put(actions, { id, completed: true, result })))
}
</script>

<template>
  <Row :title="action.title" :done="action.completed && !record" :current="current">
    <template v-if="!record" #leading>
      <Checkbox :model-value="action.completed" :aria-label="completionLabel" :disabled="isPractice && action.completed" @click="toggle" />
    </template>
    <template #meta>
      <HomeSourceLink
        v-if="detailLink" :id="returnToPlan ? `daily-source-action-${action.id}` : undefined" :label="source" :to="detailLink" :plan-date="planDate"
      />
      <span v-else-if="!hideSource">{{ source }}</span>
      <span v-if="action.result">{{ formatMinutes(action.result.minutes) }}</span>
      <time v-if="showDate" :datetime="shownDate">{{ formatDate(shownDate) }}</time>
    </template>
    <template #actions>
      <RowActions :name="action.title" :items="items" />
      <DatePopover v-model:anchor="rescheduling" :label="t('action.reschedule')" :shortcuts="scheduleShortcuts()" :date="action.date" @pick="reschedule" />
      <ActionEditor
        v-if="editor.draft" v-model="editor.draft" :action="action" :can-edit-source="canEditSource" :error="editor.error" @submit="submitEdit" @close="editor.close()"
      />
      <PracticeResultForm
        v-if="resultForm.draft" v-model="resultForm.draft" :name="action.title" :correcting="Boolean(action.result)" :error="resultForm.error" @submit="submitResult" @close="resultForm.close()"
      />
    </template>
    <template v-if="$slots.default" #default><slot /></template>
  </Row>
</template>

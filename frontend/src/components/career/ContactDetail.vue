<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { putFollowUp, saveCommunication, saveContact } from '@/career'
import type { CareerData, Communication, Contact, ContactAction } from '@/career'
import ActionLinker from '@/components/ActionLinker.vue'
import ActionRow from '@/components/ActionRow.vue'
import AddMenu from '@/components/AddMenu.vue'
import DatePopover from '@/components/DatePopover.vue'
import RecordPicker from '@/components/RecordPicker.vue'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { DropdownMenu } from '@/components/ui/dropdown-menu'
import { EmptyState } from '@/components/ui/empty-state'
import { Facts } from '@/components/ui/facts'
import { Field } from '@/components/ui/field'
import { Textarea } from '@/components/ui/input'
import { Panel } from '@/components/ui/panel'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { Select } from '@/components/ui/select'
import { toast } from '@/components/ui/toast'
import { confirmDelete } from '@/composables/delete'
import { drop, put, useForm } from '@/composables/records'
import type { Records } from '@/composables/records'
import { t } from '@/i18n'
import { addDays, formatDate } from '@/i18n/format'
import { newId, recordKey, sameRecord } from '@/new-records'
import { recordShortcuts, scheduleShortcuts } from '@/shortcuts'

const props = defineProps<{ contact: Contact; data: CareerData; records: Records<CareerData> }>()
const emit = defineEmits<{ edit: []; remove: [anchor: HTMLElement] }>()
const route = useRoute()
const router = useRouter()

// ---------- Follow-ups ----------
const followUps = computed(() => {
  const all = props.data.actions.filter((action): action is ContactAction => action.kind === 'contact' && action.contactId === props.contact.id)
  return [...all.filter(({ completed }) => !completed), ...all.filter(({ completed }) => completed).reverse()]
})
const asked = computed(() => followUps.value.find(({ id }) => sameRecord(id, route.query.action)))
const dating = ref<HTMLElement>()
const linking = ref(false)
// Counted from today, the rhythm chosen for this contact comes first.
function followUpShortcuts(from = props.data.today) {
  const { frequency } = props.contact
  return [
    ...(frequency ? [{ label: t('career.byFrequency', { n: frequency }), value: addDays(from, frequency) }] : []),
    ...scheduleShortcuts(),
  ]
}

function planFollowUp(nextDate: string) {
  const { contact } = props
  const id = newId()
  void props.records.change(() => saveContact({ nextDate }, contact.id, id), ({ actions }) => putFollowUp(actions, contact, nextDate, id))
}

// ---------- Conversations ----------
const communications = computed(() => props.data.communications.filter(({ contactId }) => contactId === props.contact.id))
const movable = computed(() => props.data.communications.filter(({ contactId, actionId }) => contactId !== props.contact.id && actionId === null).map((item) => ({
  id: item.id, label: item.notes, note: `${props.data.contacts.find(({ id }) => id === item.contactId)?.name} · ${formatDate(item.date)}`,
})))
const moving = ref(false)
const form = useForm<{ id?: number; contactId: number; date: string; notes: string; nextDate: string; followUp?: ContactAction; done: boolean; linked: boolean }>()

function openForm(record?: Communication) {
  const unrecorded = asked.value && !props.data.communications.some(({ actionId }) => actionId === asked.value!.id) ? asked.value : undefined
  const followUp = record ? undefined : unrecorded ?? followUps.value.find(({ completed }) => !completed)
  form.open({
    id: record?.id, contactId: props.contact.id, date: record?.date ?? props.data.today, notes: record?.notes ?? '', nextDate: '',
    followUp, done: Boolean(followUp && (followUp === unrecorded || followUp.date <= props.data.today)), linked: Boolean(record?.actionId),
  })
}

function submit() {
  const { id, contactId, date, notes, nextDate, followUp, done } = form.draft!
  if (id) {
    void form.send(() => change(id, { contactId, date, notes }))
    if (contactId !== props.contact.id) void router.replace({ name: 'career', query: { contact: contactId } })
  } else void form.send(() => record({ contactId, date, notes, nextDate: nextDate || undefined, actionId: done ? followUp?.id : undefined }))
}

function change(id: number, changes: Partial<Pick<Communication, 'contactId' | 'date' | 'notes'>>) {
  return props.records.apply(() => saveCommunication(changes, id), ({ communications }) => put(communications, { id, ...changes }, ({ date }) => date))
}

function record({ nextDate, actionId, ...talk }: Pick<Communication, 'contactId' | 'date' | 'notes'> & { nextDate?: string; actionId?: number }) {
  const { contact } = props
  const id = newId()
  // Another follow-up that is still open moves to the new day.
  const followUpId = nextDate && !followUps.value.some((action) => !action.completed && action.id !== actionId) ? newId() : undefined
  return props.records.apply(() => saveCommunication({ ...talk, nextDate, actionId }, id, followUpId), ({ communications, actions }) => {
    put(communications, { id, ...talk, actionId: actionId ?? null }, ({ date }) => date)
    if (actionId) put(actions, { id: actionId, completed: true })
    if (nextDate) putFollowUp(actions, contact, nextDate, followUpId)
  })
}

function moveHere(id: number) {
  moving.value = false
  void change(id, { contactId: props.contact.id }).catch((cause: Error) => toast(cause.message, { error: true }))
}

async function removeCommunication({ id, date, actionId }: Communication, anchor: HTMLElement) {
  if (await confirmDelete({
    name: t('career.talkOn', { date: formatDate(date) }), description: actionId ? t('career.deleteTalkNote') : undefined, anchor, record: { resource: 'career-communications', id },
  })) await props.records.load(({ communications }) => drop(communications, id))
}
</script>

<template>
  <Panel :title="contact.name">
    <template #actions>
      <RowActions
        visible :name="contact.name" :items="[
          { label: t('career.editContact'), icon: 'edit', run: () => emit('edit') },
          { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => emit('remove', anchor) },
        ]"
      />
    </template>
    <Facts
      :items="[
        { label: t('career.background'), value: contact.background },
        { label: t('career.frequency'), value: contact.frequency && t('career.everyDays', { n: contact.frequency }) },
      ]"
    />
    <div><Button variant="primary" icon="plus" @click="openForm()">{{ t('career.recordTalk') }}</Button></div>
  </Panel>

  <Panel :title="t('career.followUps')">
    <template v-if="!contact.actionId" #actions>
      <DropdownMenu
        :items="[
          { label: t('career.planFollowUp'), icon: 'calendar', run: (button) => { dating = button } },
          { label: t('action.linkExisting'), icon: 'link', run: () => { linking = true } },
        ]"
      ><Button size="sm" icon="plus">{{ t('career.planFollowUp') }}</Button></DropdownMenu>
    </template>
    <RowList v-if="followUps.length">
      <ActionRow v-for="action in followUps" :key="recordKey('actions', action.id)" :records="records" :action="action" hide-source show-date can-unlink :current="action === asked" />
    </RowList>
    <EmptyState v-else size="sm" :title="t('career.noFollowUps')" />
    <DatePopover v-model:anchor="dating" :label="t('career.planFollowUp')" :date="null" :shortcuts="followUpShortcuts()" @pick="planFollowUp" />
    <ActionLinker v-model:open="linking" :records="records" pending-only :source="{ kind: 'contact', sourceId: contact.id }" />
  </Panel>

  <Panel :title="t('career.talks')" :note="communications.length ? String(communications.length) : undefined">
    <template #actions>
      <AddMenu
        :label="t('career.recordTalk')" :items="[
          { label: t('career.recordTalk'), icon: 'plus', run: () => openForm() },
          ...(movable.length ? [{ label: t('career.moveTalk'), icon: 'moveIn' as const, run: () => { moving = true } }] : []),
        ]"
      />
    </template>
    <RowList v-if="communications.length">
      <Row v-for="record in communications" :key="recordKey('career-communications', record.id)" :title="formatDate(record.date)">
        <template #actions>
          <RowActions
            :name="t('career.talkOn', { date: formatDate(record.date) })" :items="[
              { label: t('career.editTalk'), icon: 'edit', run: () => openForm(record) },
              { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeCommunication(record, anchor) },
            ]"
          />
        </template>
        <p class="whitespace-pre-wrap text-muted-foreground">{{ record.notes }}</p>
      </Row>
    </RowList>
    <EmptyState v-else size="sm" :title="t('career.noTalks')" />
    <RecordPicker :open="moving" :title="t('career.moveTalk')" :items="movable" :empty="t('career.nothingToMove')" @pick="moveHere" @close="moving = false" />
    <FormDialog
      :open="Boolean(form.draft)" :title="t(form.draft?.id ? 'career.editTalk' : 'career.recordTalk')" :submit-label="t('career.saveTalk')" :error="form.error" @submit="submit" @close="form.close()"
    >
      <template v-if="form.draft">
        <Field :label="t('career.talkNotes')"><Textarea v-model="form.draft.notes" rows="4" maxlength="2000" required autofocus /></Field>
        <div class="grid gap-3 md:grid-cols-2">
          <Field :label="t('career.talkDate')"><DatePicker v-model="form.draft.date" required :shortcuts="recordShortcuts()" /></Field>
          <Field v-if="!form.draft.id" :label="t('career.nextFollowUp')" optional><DatePicker v-model="form.draft.nextDate" :shortcuts="followUpShortcuts(form.draft.date)" /></Field>
          <!-- A conversation that completed a follow-up stays with the contact of that follow-up. -->
          <Field v-else-if="data.contacts.length > 1 && !form.draft.linked" :label="t('career.contact')"><Select v-model="form.draft.contactId" :options="data.contacts.map(({ id, name }) => ({ value: id, label: name }))" /></Field>
        </div>
        <Checkbox v-if="form.draft.followUp" v-model="form.draft.done" :label="t('career.completesFollowUp', { title: form.draft.followUp.title, date: formatDate(form.draft.followUp.date) })" />
      </template>
    </FormDialog>
  </Panel>
</template>

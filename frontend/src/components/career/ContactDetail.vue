<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { moveCommunication, saveCommunication, saveContact } from '@/career'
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
import { confirmDelete } from '@/composables/delete'
import { useSaving } from '@/composables/records'
import { t } from '@/i18n'
import { addDays, formatDate } from '@/i18n/format'
import { recordShortcuts, scheduleShortcuts } from '@/shortcuts'

const props = defineProps<{ contact: Contact; data: CareerData; refresh: () => Promise<void> }>()
const emit = defineEmits<{ edit: []; remove: [anchor: HTMLElement] }>()
const route = useRoute()
const router = useRouter()
const { saving, formError, save, change } = useSaving(props.refresh)

// ---------- Follow-ups ----------
const followUps = computed(() => {
  const all = props.data.actions.filter((action): action is ContactAction => action.kind === 'contact' && action.contactId === props.contact.id)
  return [...all.filter(({ completed }) => !completed), ...all.filter(({ completed }) => completed).reverse()]
})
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

// ---------- Conversations ----------
const communications = computed(() => props.data.communications.filter(({ contactId }) => contactId === props.contact.id))
const movable = computed(() => props.data.communications.filter(({ contactId, actionId }) => contactId !== props.contact.id && actionId === null).map((item) => ({
  id: item.id, label: item.notes, note: `${props.data.contacts.find(({ id }) => id === item.contactId)?.name} · ${formatDate(item.date)}`,
})))
const moving = ref(false)
const form = ref<{ id?: number; contactId: number; date: string; notes: string; nextDate: string; followUp?: ContactAction; done: boolean; linked: boolean }>()

function openForm(record?: Communication) {
  const asked = followUps.value.find(({ id }) => String(id) === route.query.action && !props.data.communications.some(({ actionId }) => actionId === id))
  const followUp = record ? undefined : asked ?? followUps.value.find(({ completed }) => !completed)
  form.value = {
    id: record?.id, contactId: props.contact.id, date: record?.date ?? props.data.today, notes: record?.notes ?? '', nextDate: '',
    followUp, done: Boolean(followUp && (followUp === asked || followUp.date <= props.data.today)), linked: Boolean(record?.actionId),
  }
  formError.value = ''
}

function submit() {
  const { id, contactId, date, notes, nextDate, followUp, done } = form.value!
  void save(async () => {
    await saveCommunication(id ? { contactId, date, notes } : {
      contactId, date, notes, nextDate: nextDate || undefined, actionId: done ? followUp?.id : undefined,
    }, id)
    form.value = undefined
    if (contactId !== props.contact.id) await router.replace({ name: 'career', query: { contact: contactId } })
  })
}

function moveHere(id: number) {
  void save(async () => {
    await moveCommunication(id, props.contact.id)
    moving.value = false
  })
}

async function removeCommunication({ id, date, actionId }: Communication, anchor: HTMLElement) {
  if (await confirmDelete({
    name: t('career.talkOn', { date: formatDate(date) }), description: actionId ? t('career.deleteTalkNote') : undefined, anchor, record: { resource: 'career-communications', id },
  })) await props.refresh()
}
</script>

<template>
  <Panel :title="contact.name">
    <template #actions>
      <RowActions
        visible :name="contact.name" :disabled="saving" :items="[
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
      <ActionRow v-for="action in followUps" :key="action.id" :action="action" hide-source show-date can-unlink :current="String(action.id) === route.query.action" @updated="refresh" @deleted="refresh" />
    </RowList>
    <EmptyState v-else size="sm" :title="t('career.noFollowUps')" />
    <DatePopover v-model:anchor="dating" :label="t('career.planFollowUp')" :date="null" :shortcuts="followUpShortcuts()" @pick="change(() => saveContact({ nextDate: $event }, contact.id))" />
    <ActionLinker v-model:open="linking" pending-only :source="{ kind: 'contact', sourceId: contact.id }" @updated="refresh" />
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
      <Row v-for="record in communications" :key="record.id" :title="formatDate(record.date)">
        <template #actions>
          <RowActions
            :name="t('career.talkOn', { date: formatDate(record.date) })" :disabled="saving" :items="[
              { label: t('career.editTalk'), icon: 'edit', run: () => openForm(record) },
              { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeCommunication(record, anchor) },
            ]"
          />
        </template>
        <p class="whitespace-pre-wrap text-muted-foreground">{{ record.notes }}</p>
      </Row>
    </RowList>
    <EmptyState v-else size="sm" :title="t('career.noTalks')" />
    <RecordPicker :open="moving" :title="t('career.moveTalk')" :items="movable" :empty="t('career.nothingToMove')" :busy="saving" :error="formError" @pick="moveHere" @close="moving = false" />
    <FormDialog
      :open="Boolean(form)" :title="t(form?.id ? 'career.editTalk' : 'career.recordTalk')" :submit-label="t('career.saveTalk')" :busy="saving" :error="formError" @submit="submit" @close="form = undefined"
    >
      <template v-if="form">
        <Field :label="t('career.talkNotes')"><Textarea v-model="form.notes" rows="4" maxlength="2000" required autofocus /></Field>
        <div class="grid gap-3 md:grid-cols-2">
          <Field :label="t('career.talkDate')"><DatePicker v-model="form.date" required :shortcuts="recordShortcuts()" /></Field>
          <Field v-if="!form.id" :label="t('career.nextFollowUp')" optional><DatePicker v-model="form.nextDate" :shortcuts="followUpShortcuts(form.date)" /></Field>
          <!-- A conversation that completed a follow-up stays with the contact of that follow-up. -->
          <Field v-else-if="data.contacts.length > 1 && !form.linked" :label="t('career.contact')"><Select v-model="form.contactId" :options="data.contacts.map(({ id, name }) => ({ value: id, label: name }))" /></Field>
        </div>
        <Checkbox v-if="form.followUp" v-model="form.done" :label="t('career.completesFollowUp', { title: form.followUp.title, date: formatDate(form.followUp.date) })" />
      </template>
    </FormDialog>
  </Panel>
</template>

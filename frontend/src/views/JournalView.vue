<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddMenu from '@/components/AddMenu.vue'
import JournalForm from '@/components/JournalForm.vue'
import MasterDetail from '@/components/MasterDetail.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button } from '@/components/ui/button'
import { FormDialog } from '@/components/ui/dialog'
import { EmptyState } from '@/components/ui/empty-state'
import { Facts } from '@/components/ui/facts'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { Select } from '@/components/ui/select'
import { toast } from '@/components/ui/toast'
import { confirmDelete } from '@/composables/delete'
import { isCompact } from '@/composables/media'
import { drop, put, useForm, useRecords, watchRecords } from '@/composables/records'
import { t } from '@/i18n'
import { addDays, formatDate, formatFullDate, formatMonth } from '@/i18n/format'
import {
  blankJournal, journalFields, journalText, journalValues, mergeJournal, readJournal, sameJournal, saveJournalEntry, trimmedJournal,
} from '@/journal'
import type { JournalEntry, JournalValues } from '@/journal'
import { dropJournalDraft, journalDrafts, keepJournalDraft } from '@/journal-drafts'
import { copyText } from '@/lib/clipboard'
import { newId, recordKey, sameRecord } from '@/new-records'
import { useQuickCreate } from '@/quick-create'

const route = useRoute()
const router = useRouter()
const { data, loadError, load, apply } = useRecords(readJournal)

const entries = computed(() => data.value?.entries ?? [])
const entryOn = (day: string) => entries.value.find(({ date }) => date === day)
const chosen = computed(() => entries.value.find(({ id }) => sameRecord(id, route.query.entry)))

// One month at a time: that of the chosen entry, the one in the address, or the latest.
const months = computed(() => [...new Set(entries.value.map(({ date }) => date.slice(0, 7)))])
const month = computed(() => chosen.value?.date.slice(0, 7) ?? months.value.find((value) => value === route.query.month) ?? months.value[0])
const monthOptions = computed(() => months.value.map((value) => ({ value, label: formatMonth(value) })))
const shown = computed(() => entries.value.filter(({ date }) => date.slice(0, 7) === month.value))
// Beside the list there is always an entry to read; alone on a narrow screen the list comes first.
const entry = computed(() => chosen.value ?? (isCompact.value ? undefined : shown.value[0]))
const firstWords = (item: JournalEntry) => journalFields.map((field) => item[field]).find(Boolean)

// ---------- Writing ----------
const form = useForm<{
  /** The day it was opened for, under which the draft is kept. */
  day: string
  id?: number
  saved: JournalValues
  values: JournalValues
  /** The text it opened with, to tell whether closing it means giving something up. None once it was sent. */
  opened?: JournalValues
}>()
const sending = ref<string[]>([])
watchRecords(['entry'], () => form.close())
watch(() => form.draft, (draft) => { if (draft) keepJournalDraft(draft.day, draft.saved, draft.values) }, { deep: true })

function contentOf(day: string) {
  const existing = entryOn(day)
  const saved = existing ? journalValues(existing) : blankJournal(day)
  const kept = journalDrafts.value[day]
  return { id: existing?.id, saved, values: kept ? mergeJournal(kept.from, saved, kept.values) : { ...saved } }
}

function openDay(day: string) {
  const content = contentOf(day)
  form.open({ day, ...content, opened: { ...content.values } })
}

/** Today, or once that is written the latest day before it that is not. */
function openNextDay() {
  let day = data.value!.today
  while (entryOn(day)) day = addDays(day, -1)
  openDay(day)
}

function closeForm() {
  // Closing a form with changes has asked first. One that only brought back a draft leaves it where it was.
  const { day, values, opened } = form.draft!
  if (!opened || !sameJournal(values, opened)) dropJournalDraft(day)
  form.close()
}

const taken = computed(() => {
  if (!form.draft) return false
  const other = entryOn(form.draft.values.date)
  return Boolean(other && !sameRecord(other.id, form.draft.id))
})
const blank = computed(() => !form.draft || journalFields.every((field) => !form.draft!.values[field].trim()))
const previousHope = computed(() => form.draft && entryOn(addDays(form.draft.values.date, -1))?.hope)

function mergeIntoDay() {
  const { day: before, values: written } = form.draft!
  const day = written.date
  const content = contentOf(day)
  if (before !== day) dropJournalDraft(before)
  form.open({ day, ...content, values: mergeJournal(blankJournal(day), content.values, written) })
}

function submit() {
  const { id = newId(), day, values: written } = form.draft!
  const values = trimmedJournal(written)
  form.draft!.opened = undefined // Should it open again after a failed save, closing it gives the text up.
  void form.send(async () => {
    sending.value = [...sending.value, day]
    try {
      await apply(() => saveJournalEntry(values, id), (all) => put(all.entries, { id, ...values }, ({ date }) => date))
      const kept = journalDrafts.value[day]
      if (kept && sameJournal(kept.values, values)) dropJournalDraft(day)
    } finally {
      sending.value = sending.value.filter((item) => item !== day)
    }
  })
  void router.replace({ name: 'journal', query: { entry: id } })
}

// ---------- Left unfinished ----------
const unfinished = computed(() => Object.keys(journalDrafts.value).filter((day) => day !== form.draft?.day && !sending.value.includes(day)).sort())
// A page that was closed right after 保存 never heard that it worked.
watch([entries, unfinished], () => {
  for (const day of unfinished.value) {
    const { values } = journalDrafts.value[day]!
    const saved = entryOn(values.date)
    if (saved && sameJournal(saved, values)) dropJournalDraft(day)
  }
})

function discard(day: string, anchor: HTMLElement) {
  return confirmDelete({ name: t('journal.draftOf', { date: formatDate(day) }), anchor, remove: async () => dropJournalDraft(day) })
}

// ---------- Reading ----------
async function copy(item: JournalEntry) {
  if (await copyText(journalText(item))) toast(t('journal.copied'))
  else toast(t('journal.copyFailed'), { error: true })
}

async function remove(item: JournalEntry, anchor: HTMLElement) {
  if (!await confirmDelete({ name: t('journal.entryOf', { date: formatDate(item.date) }), anchor, record: { resource: 'journal-entries', id: item.id } })) return
  if (chosen.value?.id === item.id) await router.replace({ name: 'journal', query: { month: month.value } })
  await load((all) => drop(all.entries, item.id))
}

useQuickCreate('journal', () => Boolean(data.value && !loadError.value), () => openDay(data.value!.today))
</script>

<template>
  <PageHeader :title="t('nav.journal')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <template v-if="data">
      <Panel v-if="unfinished.length && !(isCompact && chosen)" :title="t('journal.unfinished')">
        <RowList>
          <Row v-for="day in unfinished" :key="day" :title="formatFullDate(day)">
            <template #trailing><Button size="sm" icon="edit" @click="openDay(day)">{{ t('journal.resume') }}</Button></template>
            <template #actions>
              <RowActions :name="t('journal.draftOf', { date: formatDate(day) })" :items="[{ label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void discard(day, anchor) }]" />
            </template>
          </Row>
        </RowList>
      </Panel>
      <Panel v-if="!entries.length">
        <EmptyState icon="journal" :title="t('journal.none')" :description="t('journal.noneHint')">
          <Button variant="primary" icon="plus" @click="openNextDay">{{ t('journal.new') }}</Button>
        </EmptyState>
      </Panel>
      <MasterDetail v-else :open="Boolean(chosen)" :back="{ name: 'journal', query: { month } }" :back-label="t('journal.list')">
        <template #list>
          <Panel :title="t('journal.list')" :note="t('journal.count', { n: shown.length })">
            <template v-if="entryOn(data.today)" #actions><AddMenu :label="t('journal.new')" :items="[{ label: t('journal.new'), run: openNextDay }]" /></template>
            <Button v-if="!entryOn(data.today) && !unfinished.includes(data.today)" variant="primary" icon="plus" @click="openDay(data.today)">{{ t('journal.writeToday') }}</Button>
            <div v-if="months.length > 1">
              <Select :model-value="month" :label="t('journal.filterMonth')" :options="monthOptions" @update:model-value="(value) => router.push({ name: 'journal', query: { month: value } })" />
            </div>
            <RowList :aria-label="month && formatMonth(month)">
              <Row
                v-for="item in shown" :key="recordKey('journal-entries', item.id)" :title="formatDate(item.date)" :to="{ name: 'journal', query: { entry: item.id } }"
                :current="item.id === entry?.id && !isCompact"
              >
                <template #meta><span class="line-clamp-1">{{ firstWords(item) }}</span></template>
              </Row>
            </RowList>
          </Panel>
        </template>
        <Panel v-if="entry" :title="formatFullDate(entry.date)">
          <template #actions>
            <RowActions
              visible :name="t('journal.entryOf', { date: formatDate(entry.date) })" :items="[
                { label: t('journal.copy'), icon: 'copy', run: () => void copy(entry!) },
                { label: t('common.edit'), icon: 'edit', run: () => openDay(entry!.date) },
                { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void remove(entry!, anchor) },
              ]"
            />
          </template>
          <Facts :items="journalFields.map((field) => ({ label: t(`journal.${field}`), value: entry![field] }))" />
        </Panel>
      </MasterDetail>
      <FormDialog
        :open="Boolean(form.draft)" :title="t(form.draft?.id ? 'journal.edit' : 'journal.new')" :submit-label="t('journal.save')" :submit-disabled="blank || taken"
        :error="form.error" @submit="submit" @close="closeForm"
      >
        <JournalForm v-if="form.draft" v-model="form.draft.values" :previous-hope="previousHope" :taken="taken" :can-merge="!form.draft.id" @merge="mergeIntoDay" />
      </FormDialog>
    </template>
  </AsyncContent>
</template>

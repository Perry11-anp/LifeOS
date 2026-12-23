<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddMenu from '@/components/AddMenu.vue'
import LibraryActions from '@/components/LibraryActions.vue'
import MasterDetail from '@/components/MasterDetail.vue'
import RecordPicker from '@/components/RecordPicker.vue'
import WorkImage from '@/components/WorkImage.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button } from '@/components/ui/button'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import type { MenuItem } from '@/components/ui/dropdown-menu'
import { EmptyState } from '@/components/ui/empty-state'
import { Field } from '@/components/ui/field'
import { FileInput } from '@/components/ui/file-input'
import { Input, Textarea } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { Select } from '@/components/ui/select'
import { confirmDelete } from '@/composables/delete'
import { isCompact } from '@/composables/media'
import { drop, put, useForm, useRecords, watchRecords } from '@/composables/records'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import { encodeImage, moveHobbyEntry, readHobbies, saveCollection, saveHobbyEntry } from '@/library'
import type { Collection, HobbyEntry } from '@/library'
import { newId, recordKey, sameRecord } from '@/new-records'
import { recordShortcuts } from '@/shortcuts'

const route = useRoute()
const router = useRouter()
const records = useRecords(readHobbies)
const { data, loadError, load, apply, change } = records

const chosen = computed(() => data.value?.hobbies.find((item) => sameRecord(item.id, route.query.hobby)))
// Beside the list there is always a hobby to look at; alone on a narrow screen the list comes first.
const hobby = computed(() => chosen.value ?? (isCompact.value ? undefined : data.value?.hobbies[0]))
const inHobby = (id: number) => data.value?.entries.filter((item) => item.hobbyId === id) ?? []
const entries = computed(() => hobby.value ? inHobby(hobby.value.id) : [])
const movable = computed(() => data.value?.entries.filter((item) => item.hobbyId !== hobby.value?.id).map((item) => ({
  id: item.id, label: item.name, note: data.value?.hobbies.find(({ id }) => id === item.hobbyId)?.name,
})))
const kinds = ['activity', 'work'] as const
const kindOptions = computed(() => kinds.map((value) => ({ value, label: t(`hobbies.kind.${value}`) })))

const hobbyForm = useForm<Omit<Collection, 'id'> & { id?: number }>()
const entryForm = useForm<Omit<HobbyEntry, 'id' | 'rating'> & { id?: number; rating: number | string }>()
const image = ref<File>()
const moving = ref(false)
watchRecords(['hobby'], () => {
  hobbyForm.close()
  entryForm.close()
  moving.value = false
})

const newestEntry = ({ date }: HobbyEntry) => date

function openHobby(item?: Collection) {
  hobbyForm.open({ id: item?.id, name: item?.name ?? '', description: item?.description ?? '' })
}

function openEntry(kind: HobbyEntry['kind'], item?: HobbyEntry) {
  if (!hobby.value) return
  entryForm.open({
    id: item?.id, hobbyId: hobby.value.id, name: item?.name ?? '', kind,
    date: item?.date ?? data.value?.today ?? '', notes: item?.notes ?? '', location: item?.location ?? '',
    rating: item?.rating ?? '', attachmentId: item?.attachmentId ?? null,
  })
  image.value = undefined
}

function submitHobby() {
  const { id = newId(), ...values } = hobbyForm.draft!
  void hobbyForm.send(() => apply(() => saveCollection('hobbies', values, id), ({ hobbies }) => put(hobbies, { id, ...values })))
  void router.replace({ name: 'hobbies', query: { hobby: id } })
}

function submitEntry() {
  const { id = newId(), rating, attachmentId, ...rest } = entryForm.draft!
  const values = { ...rest, rating: rating === '' ? null : Number(rating) }
  const file = image.value
  const show = async (work: () => Promise<unknown>) => {
    const saving = apply(work, ({ entries: all }) => put(all, { id, attachmentId, ...values }, newestEntry))
    if (values.hobbyId !== hobby.value?.id) await router.replace({ name: 'hobbies', query: { hobby: values.hobbyId } })
    await saving
  }
  // An image takes a while to send and cannot be shown before, so the form waits for it.
  void entryForm.send(async () => {
    if (!file) return show(() => saveHobbyEntry(values, id))
    await saveHobbyEntry({ ...values, image: await encodeImage(file) }, id)
    void show(async () => undefined)
  }, { wait: Boolean(file) })
}

function moveHere(id: number) {
  const hobbyId = hobby.value!.id
  moving.value = false
  void change(() => moveHobbyEntry(id, hobbyId), ({ entries: all }) => put(all, { id, hobbyId }))
}

async function removeHobby(item: Collection, anchor: HTMLElement) {
  const along = inHobby(item.id).length
  if (!await confirmDelete({
    name: item.name, description: t('hobbies.deleteNote'), anchor, record: { resource: 'hobbies', id: item.id },
    details: along ? [t('hobbies.entryCount', { n: along })] : undefined,
  })) return
  if (chosen.value?.id === item.id) await router.replace({ name: 'hobbies' })
  await load(({ hobbies }) => drop(hobbies, item.id))
}

function entryActions(entry: HobbyEntry): MenuItem[] {
  const removeImage = async (anchor: HTMLElement, id: number) => {
    if (await confirmDelete({ name: t('hobbies.imageOf', { name: entry.name }), description: t('hobbies.deleteImageNote'), anchor, record: { resource: 'attachments', id } })) {
      await load(({ entries: all }) => put(all, { id: entry.id, attachmentId: null }))
    }
  }
  const remove = async (anchor: HTMLElement) => {
    if (await confirmDelete({
      name: entry.name, description: entry.attachmentId ? t('hobbies.deleteEntryNote') : undefined, anchor, record: { resource: 'hobby-entries', id: entry.id },
    })) await load(({ entries: all }) => drop(all, entry.id))
  }
  return [
    { label: t('hobbies.editEntry'), icon: 'edit', run: () => openEntry(entry.kind, entry) },
    ...(entry.attachmentId ? [{
      label: t('hobbies.deleteImage'), icon: 'image' as const, destructive: true,
      run: (anchor: HTMLElement) => void removeImage(anchor, entry.attachmentId!),
    }] : []),
    { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void remove(anchor) },
  ]
}
</script>

<template>
  <PageHeader :title="t('nav.hobbies')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <template v-if="data">
      <Panel v-if="!data.hobbies.length">
        <EmptyState icon="palette" :title="t('hobbies.none')" :description="t('hobbies.noneHint')">
          <Button variant="primary" icon="plus" @click="openHobby()">{{ t('hobbies.new') }}</Button>
        </EmptyState>
      </Panel>
      <MasterDetail v-else :open="Boolean(chosen)" :back="{ name: 'hobbies' }" :back-label="t('hobbies.list')">
        <template #list>
          <Panel :title="t('hobbies.list')">
            <template #actions><AddMenu :label="t('hobbies.new')" :items="[{ label: t('hobbies.new'), run: () => openHobby() }]" /></template>
            <RowList>
              <Row
                v-for="item in data.hobbies" :key="recordKey('hobbies', item.id)" :title="item.name" :to="{ name: 'hobbies', query: { hobby: item.id } }" :current="item.id === hobby?.id && !isCompact"
              ><template #meta><span>{{ t('hobbies.entryCount', { n: inHobby(item.id).length }) }}</span></template></Row>
            </RowList>
          </Panel>
        </template>
        <template v-if="hobby">
          <Panel :title="hobby.name">
            <template #actions>
              <RowActions
                visible :name="hobby.name" :items="[
                  { label: t('hobbies.edit'), icon: 'edit', run: () => openHobby(hobby) },
                  { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeHobby(hobby!, anchor) },
                ]"
              />
              <AddMenu
                :label="t('hobbies.addEntry')" :items="[
                  { label: t('hobbies.addActivity'), icon: 'plus', run: () => openEntry('activity') },
                  { label: t('hobbies.addWork'), icon: 'image', run: () => openEntry('work') },
                  ...(movable?.length ? [{ label: t('hobbies.moveIn'), icon: 'moveIn' as const, run: () => { moving = true } }] : []),
                ]"
              />
            </template>
            <p v-if="hobby.description" class="whitespace-pre-wrap text-muted-foreground">{{ hobby.description }}</p>
            <div v-if="entries.length" class="grid gap-x-4 gap-y-3 md:grid-cols-2">
              <section v-for="kind in kinds" :key="kind" :aria-label="t(`hobbies.kind.${kind}`)" :class="{ 'max-md:hidden': !entries.some((entry) => entry.kind === kind) }">
                <h3 class="mb-1 text-caption text-muted-foreground">{{ t(`hobbies.kind.${kind}`) }}</h3>
                <RowList>
                  <Row v-for="entry in entries.filter((item) => item.kind === kind)" :key="recordKey('hobby-entries', entry.id)" :title="entry.name">
                    <template #meta>
                      <time :datetime="entry.date">{{ formatDate(entry.date) }}</time>
                      <span v-if="entry.location">{{ entry.location }}</span>
                      <span v-if="entry.rating" class="tabular-nums">{{ t('hobbies.rated', { rating: entry.rating }) }}</span>
                    </template>
                    <template #actions><RowActions :name="entry.name" :items="entryActions(entry)" /></template>
                    <template v-if="entry.notes || entry.attachmentId" #default>
                      <p v-if="entry.notes" class="whitespace-pre-wrap text-muted-foreground">{{ entry.notes }}</p>
                      <WorkImage v-if="entry.attachmentId" :key="entry.attachmentId" :attachment-id="entry.attachmentId" :name="entry.name" />
                    </template>
                  </Row>
                </RowList>
                <p v-if="!entries.some((entry) => entry.kind === kind)" class="py-1 text-faint-foreground">{{ t('hobbies.emptyKind') }}</p>
              </section>
            </div>
            <EmptyState v-else icon="palette" :title="t('hobbies.noEntries')" :description="t('hobbies.noEntriesHint')">
              <Button icon="plus" @click="openEntry('activity')">{{ t('hobbies.addActivity') }}</Button>
            </EmptyState>
          </Panel>
          <LibraryActions
            :key="recordKey('hobbies', hobby.id)" :records="records" :today="data.today" :source="{ kind: 'hobby', hobbyId: hobby.id }"
            :actions="data.actions.filter((action) => action.hobbyId === hobby?.id)" :add-label="t('hobbies.planNext')"
          />
        </template>
      </MasterDetail>

      <RecordPicker :open="moving" :title="t('hobbies.moveIn')" :items="movable" :empty="t('hobbies.nothingToMove')" @pick="moveHere" @close="moving = false" />
      <FormDialog
        :open="Boolean(hobbyForm.draft)" :title="t(hobbyForm.draft?.id ? 'hobbies.edit' : 'hobbies.new')" :submit-label="t('hobbies.save')"
        :error="hobbyForm.error" @submit="submitHobby" @close="hobbyForm.close()"
      >
        <template v-if="hobbyForm.draft">
          <Field :label="t('hobbies.name')"><Input v-model="hobbyForm.draft.name" maxlength="200" required autofocus /></Field>
          <Field :label="t('hobbies.description')" optional><Textarea v-model="hobbyForm.draft.description" rows="2" maxlength="2000" /></Field>
        </template>
      </FormDialog>
      <FormDialog
        :open="Boolean(entryForm.draft)" :title="t(entryForm.draft?.id ? 'hobbies.editEntry' : 'hobbies.addEntry')" :submit-label="t('hobbies.saveEntry')"
        :busy="entryForm.busy" :error="entryForm.error" @submit="submitEntry" @close="entryForm.close()"
      >
        <template v-if="entryForm.draft">
          <Field :label="t('hobbies.kindLabel')" group><SegmentedControl v-model="entryForm.draft.kind" :label="t('hobbies.kindLabel')" :options="kindOptions" /></Field>
          <Field :label="t('hobbies.entryName')"><Input v-model="entryForm.draft.name" maxlength="200" required autofocus /></Field>
          <div class="grid gap-3 md:grid-cols-2">
            <Field :label="t('hobbies.entryDate')"><DatePicker v-model="entryForm.draft.date" required :shortcuts="recordShortcuts()" /></Field>
            <Field :label="t('hobbies.location')" optional><Input v-model="entryForm.draft.location" maxlength="200" /></Field>
            <Field :label="t('hobbies.rating')" optional><Input v-model="entryForm.draft.rating" type="number" min="1" max="10" step="1" inputmode="numeric" /></Field>
            <Field v-if="data.hobbies.length > 1" :label="t('hobbies.hobby')">
              <Select v-model="entryForm.draft.hobbyId" :options="data.hobbies.map(({ id, name }) => ({ value: id, label: name }))" />
            </Field>
          </div>
          <Field :label="t('hobbies.image')" optional :hint="entryForm.draft.attachmentId ? t('hobbies.replaceImageHint') : undefined">
            <FileInput v-model="image" accept="image/png,image/jpeg,image/webp" icon="image" :label="t('hobbies.chooseImage')" />
          </Field>
          <Field :label="t('hobbies.notes')" optional><Textarea v-model="entryForm.draft.notes" rows="4" maxlength="8000" /></Field>
        </template>
      </FormDialog>
    </template>
  </AsyncContent>
</template>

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
import { useRecords } from '@/composables/records'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import { encodeImage, moveHobbyEntry, readHobbies, saveCollection, saveHobbyEntry } from '@/library'
import type { Collection, HobbyEntry } from '@/library'
import { recordShortcuts } from '@/shortcuts'

const route = useRoute()
const router = useRouter()
const { data, loadError, formError, saving, load, save } = useRecords(readHobbies)

const chosen = computed(() => data.value?.hobbies.find((item) => String(item.id) === route.query.hobby))
// Beside the list there is always a hobby to look at; alone on a narrow screen the list comes first.
const hobby = computed(() => chosen.value ?? (isCompact.value ? undefined : data.value?.hobbies[0]))
const inHobby = (id: number) => data.value?.entries.filter((item) => item.hobbyId === id) ?? []
const entries = computed(() => hobby.value ? inHobby(hobby.value.id) : [])
const movable = computed(() => data.value?.entries.filter((item) => item.hobbyId !== hobby.value?.id).map((item) => ({
  id: item.id, label: item.name, note: data.value?.hobbies.find(({ id }) => id === item.hobbyId)?.name,
})))
const kinds = ['activity', 'work'] as const
const kindOptions = computed(() => kinds.map((value) => ({ value, label: t(`hobbies.kind.${value}`) })))

const hobbyForm = ref<Omit<Collection, 'id'> & { id?: number }>()
const entryForm = ref<Omit<HobbyEntry, 'id' | 'rating'> & { id?: number; rating: number | string }>()
const image = ref<File>()
const moving = ref(false)
watch(() => route.query.hobby, () => {
  hobbyForm.value = undefined
  entryForm.value = undefined
  moving.value = false
})

function openHobby(item?: Collection) {
  hobbyForm.value = { id: item?.id, name: item?.name ?? '', description: item?.description ?? '' }
  formError.value = ''
}

function openEntry(kind: HobbyEntry['kind'], item?: HobbyEntry) {
  if (!hobby.value) return
  entryForm.value = {
    id: item?.id, hobbyId: hobby.value.id, name: item?.name ?? '', kind,
    date: item?.date ?? data.value?.today ?? '', notes: item?.notes ?? '', location: item?.location ?? '',
    rating: item?.rating ?? '', attachmentId: item?.attachmentId ?? null,
  }
  image.value = undefined
  formError.value = ''
}

function submitHobby() {
  const { id, ...values } = hobbyForm.value!
  void save(async () => {
    const item = await saveCollection('hobbies', values, id)
    hobbyForm.value = undefined
    await router.replace({ name: 'hobbies', query: { hobby: item.id } })
  })
}

function submitEntry() {
  const { id, attachmentId: _kept, rating, ...values } = entryForm.value!
  void save(async () => {
    const entry = await saveHobbyEntry({
      ...values, rating: rating === '' ? null : Number(rating),
      image: image.value ? await encodeImage(image.value) : undefined,
    }, id)
    entryForm.value = undefined
    if (entry.hobbyId !== hobby.value?.id) await router.replace({ name: 'hobbies', query: { hobby: entry.hobbyId } })
  })
}

function moveHere(id: number) {
  const hobbyId = hobby.value!.id
  void save(async () => {
    await moveHobbyEntry(id, hobbyId)
    moving.value = false
  })
}

async function removeHobby(item: Collection, anchor: HTMLElement) {
  const along = inHobby(item.id).length
  if (!await confirmDelete({
    name: item.name, description: t('hobbies.deleteNote'), anchor, record: { resource: 'hobbies', id: item.id },
    details: along ? [t('hobbies.entryCount', { n: along })] : undefined,
  })) return
  if (chosen.value?.id === item.id) await router.replace({ name: 'hobbies' })
  await load()
}

function entryActions(entry: HobbyEntry): MenuItem[] {
  const remove = async (name: string, description: string | undefined, anchor: HTMLElement, record: { resource: string; id: number }) => {
    if (await confirmDelete({ name, description, anchor, record })) await load()
  }
  return [
    { label: t('hobbies.editEntry'), icon: 'edit', run: () => openEntry(entry.kind, entry) },
    ...(entry.attachmentId ? [{
      label: t('hobbies.deleteImage'), icon: 'image' as const, destructive: true,
      run: (anchor: HTMLElement) => void remove(t('hobbies.imageOf', { name: entry.name }), t('hobbies.deleteImageNote'), anchor, { resource: 'attachments', id: entry.attachmentId! }),
    }] : []),
    {
      label: t('common.delete'), icon: 'trash', destructive: true,
      run: (anchor) => void remove(entry.name, entry.attachmentId ? t('hobbies.deleteEntryNote') : undefined, anchor, { resource: 'hobby-entries', id: entry.id }),
    },
  ]
}
</script>

<template>
  <PageHeader :title="t('nav.hobbies')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load">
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
                v-for="item in data.hobbies" :key="item.id" :title="item.name" :to="{ name: 'hobbies', query: { hobby: item.id } }" :current="item.id === hobby?.id && !isCompact"
              ><template #meta><span>{{ t('hobbies.entryCount', { n: inHobby(item.id).length }) }}</span></template></Row>
            </RowList>
          </Panel>
        </template>
        <template v-if="hobby">
          <Panel :title="hobby.name">
            <template #actions>
              <RowActions
                visible :name="hobby.name" :disabled="saving" :items="[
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
                <h3 class="mb-0.5 text-caption text-muted-foreground">{{ t(`hobbies.kind.${kind}`) }}</h3>
                <RowList>
                  <Row v-for="entry in entries.filter((item) => item.kind === kind)" :key="entry.id" :title="entry.name">
                    <template #meta>
                      <time :datetime="entry.date">{{ formatDate(entry.date) }}</time>
                      <span v-if="entry.location">{{ entry.location }}</span>
                      <span v-if="entry.rating" class="tabular-nums">{{ t('hobbies.rated', { rating: entry.rating }) }}</span>
                    </template>
                    <template #actions><RowActions :name="entry.name" :items="entryActions(entry)" :disabled="saving" /></template>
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
            :key="hobby.id" :today="data.today" :source="{ kind: 'hobby', hobbyId: hobby.id }"
            :actions="data.actions.filter((action) => action.hobbyId === hobby?.id)" :add-label="t('hobbies.planNext')" @updated="load"
          />
        </template>
      </MasterDetail>

      <RecordPicker :open="moving" :title="t('hobbies.moveIn')" :items="movable" :empty="t('hobbies.nothingToMove')" :busy="saving" :error="formError" @pick="moveHere" @close="moving = false" />
      <FormDialog
        :open="Boolean(hobbyForm)" :title="t(hobbyForm?.id ? 'hobbies.edit' : 'hobbies.new')" :submit-label="t('hobbies.save')"
        :busy="saving" :error="formError" @submit="submitHobby" @close="hobbyForm = undefined"
      >
        <template v-if="hobbyForm">
          <Field :label="t('hobbies.name')"><Input v-model="hobbyForm.name" maxlength="200" required autofocus /></Field>
          <Field :label="t('hobbies.description')" optional><Textarea v-model="hobbyForm.description" rows="2" maxlength="2000" /></Field>
        </template>
      </FormDialog>
      <FormDialog
        :open="Boolean(entryForm)" :title="t(entryForm?.id ? 'hobbies.editEntry' : 'hobbies.addEntry')" :submit-label="t('hobbies.saveEntry')"
        :busy="saving" :error="formError" @submit="submitEntry" @close="entryForm = undefined"
      >
        <template v-if="entryForm">
          <Field :label="t('hobbies.kindLabel')" group><SegmentedControl v-model="entryForm.kind" :label="t('hobbies.kindLabel')" :options="kindOptions" /></Field>
          <Field :label="t('hobbies.entryName')"><Input v-model="entryForm.name" maxlength="200" required autofocus /></Field>
          <div class="grid gap-3 md:grid-cols-2">
            <Field :label="t('hobbies.entryDate')"><DatePicker v-model="entryForm.date" required :shortcuts="recordShortcuts()" /></Field>
            <Field :label="t('hobbies.location')" optional><Input v-model="entryForm.location" maxlength="200" /></Field>
            <Field :label="t('hobbies.rating')" optional><Input v-model="entryForm.rating" type="number" min="1" max="10" step="1" inputmode="numeric" /></Field>
            <Field v-if="data.hobbies.length > 1" :label="t('hobbies.hobby')">
              <Select v-model="entryForm.hobbyId" :options="data.hobbies.map(({ id, name }) => ({ value: id, label: name }))" />
            </Field>
          </div>
          <Field :label="t('hobbies.image')" optional :hint="entryForm.attachmentId ? t('hobbies.replaceImageHint') : undefined">
            <FileInput v-model="image" accept="image/png,image/jpeg,image/webp" icon="image" :label="t('hobbies.chooseImage')" />
          </Field>
          <Field :label="t('hobbies.notes')" optional><Textarea v-model="entryForm.notes" rows="4" maxlength="8000" /></Field>
        </template>
      </FormDialog>
    </template>
  </AsyncContent>
</template>

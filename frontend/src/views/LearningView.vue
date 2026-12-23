<script setup lang="ts">
import { computed, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddMenu from '@/components/AddMenu.vue'
import LibraryActions from '@/components/LibraryActions.vue'
import MasterDetail from '@/components/MasterDetail.vue'
import RecordPicker from '@/components/RecordPicker.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button } from '@/components/ui/button'
import { FormDialog } from '@/components/ui/dialog'
import { EmptyState } from '@/components/ui/empty-state'
import { Facts } from '@/components/ui/facts'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { TaskProgress } from '@/components/ui/progress'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { Select } from '@/components/ui/select'
import { confirmDelete } from '@/composables/delete'
import { isCompact } from '@/composables/media'
import { drop, put, useForm, useRecords, watchRecords } from '@/composables/records'
import { focusInitialDashboardRecord } from '@/home-source'
import { t } from '@/i18n'
import { moveLearningResource, readLearning, resourceKinds, resourceStates, saveCollection, saveResource, setResourceStatus } from '@/library'
import type { Collection, LearningResource } from '@/library'
import { newId, recordKey, sameRecord } from '@/new-records'

const route = useRoute()
const router = useRouter()
const resourcePanel = useTemplateRef<{ $el: HTMLElement }>('resource-panel')
focusInitialDashboardRecord(() => resourcePanel.value?.$el.querySelector('h2') ?? null)
const records = useRecords(readLearning)
const { data, loadError, load, apply, change } = records

const resource = computed(() => data.value?.resources.find((item) => sameRecord(item.id, route.query.resource)))
const resourceStatus = computed({
  get: () => resource.value!.status,
  set: (status) => {
    const { id } = resource.value!
    void change(() => setResourceStatus(id, status), ({ resources: all }) => put(all, { id, status }))
  },
})
const chosen = computed(() => data.value?.directions.find((item) =>
  resource.value ? item.id === resource.value.directionId : sameRecord(item.id, route.query.direction)))
// Beside the list there is always a subject to look at; alone on a narrow screen the list comes first.
const direction = computed(() => chosen.value ?? (isCompact.value ? undefined : data.value?.directions[0]))
const inDirection = (id: number) => data.value?.resources.filter((item) => item.directionId === id) ?? []
const resources = computed(() => direction.value ? inDirection(direction.value.id) : [])
const learned = (items: readonly LearningResource[]) => items.filter((item) => item.status === 'completed').length
const movable = computed(() => data.value?.resources.filter((item) => item.directionId !== direction.value?.id).map((item) => ({
  id: item.id, label: item.name, note: data.value?.directions.find(({ id }) => id === item.directionId)?.name,
})))
const stateOptions = computed(() => resourceStates.map((value) => ({ value, label: t(`learning.state.${value}`) })))
const kindOptions = computed(() => resourceKinds.map((value) => ({ value, label: t(`learning.kind.${value}`) })))

const directionForm = useForm<Omit<Collection, 'id'> & { id?: number }>()
const resourceForm = useForm<Omit<LearningResource, 'id'> & { id?: number }>()
const moving = ref(false)
watchRecords(['direction', 'resource'], () => {
  directionForm.close()
  resourceForm.close()
  moving.value = false
})

function openDirection(item?: Collection) {
  directionForm.open({ id: item?.id, name: item?.name ?? '', description: item?.description ?? '' })
}

function openResource(item?: LearningResource) {
  if (!direction.value) return
  resourceForm.open({
    id: item?.id, directionId: direction.value.id, name: item?.name ?? '', kind: item?.kind ?? 'book',
    status: item?.status ?? 'planned', notes: item?.notes ?? '', application: item?.application ?? '',
  })
}

function submitDirection() {
  const { id = newId(), ...values } = directionForm.draft!
  void directionForm.send(() => apply(() => saveCollection('learning-directions', values, id), ({ directions }) => put(directions, { id, ...values })))
  void router.replace({ name: 'learning', query: { direction: id } })
}

function submitResource() {
  const { id: existing, ...values } = resourceForm.draft!
  const id = existing ?? newId()
  void resourceForm.send(() => apply(() => saveResource(values, id), ({ resources: all }) => put(all, { id, ...values })))
  void router.replace({ name: 'learning', query: existing ? { resource: id } : { direction: values.directionId } })
}

function moveHere(id: number) {
  const directionId = direction.value!.id
  moving.value = false
  void change(() => moveLearningResource(id, directionId), ({ resources: all }) => put(all, { id, directionId }))
}

async function removeDirection(item: Collection, anchor: HTMLElement) {
  const along = inDirection(item.id).length
  if (!await confirmDelete({
    name: item.name, description: t('learning.deleteDirectionNote'), anchor, record: { resource: 'learning-directions', id: item.id },
    details: along ? [t('learning.resourceCount', { n: along })] : undefined,
  })) return
  if (chosen.value?.id === item.id) await router.replace({ name: 'learning' })
  await load(({ directions }) => drop(directions, item.id))
}

async function removeResource(item: LearningResource, anchor: HTMLElement) {
  if (!await confirmDelete({
    name: item.name, description: t('learning.deleteResourceNote'), anchor, record: { resource: 'learning-resources', id: item.id },
  })) return
  if (resource.value?.id === item.id) await router.replace({ name: 'learning', query: { direction: item.directionId } })
  await load(({ resources: all }) => drop(all, item.id))
}
</script>

<template>
  <PageHeader :title="t('nav.learning')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <template v-if="data">
      <Panel v-if="!data.directions.length">
        <EmptyState icon="book" :title="t('learning.noDirections')" :description="t('learning.noDirectionsHint')">
          <Button variant="primary" icon="plus" @click="openDirection()">{{ t('learning.newDirection') }}</Button>
        </EmptyState>
      </Panel>
      <MasterDetail
        v-else :open="Boolean(chosen)" :nested="Boolean(resource)"
        :back="{ name: 'learning', query: { direction: resource?.directionId } }" :back-label="resource ? direction!.name : t('learning.directions')"
      >
        <template #list>
          <Panel :title="t('learning.directions')">
            <template #actions><AddMenu :label="t('learning.newDirection')" :items="[{ label: t('learning.newDirection'), run: () => openDirection() }]" /></template>
            <TaskProgress v-if="isCompact" :label="t('learning.allProgress')" :completed="learned(data.resources)" :total="data.resources.length" />
            <RowList>
              <Row
                v-for="item in data.directions" :key="recordKey('learning-directions', item.id)" :title="item.name" :to="{ name: 'learning', query: { direction: item.id } }" :current="item.id === direction?.id && !isCompact"
              ><template #meta><span>{{ t('learning.resourceCount', { n: inDirection(item.id).length }) }}</span></template></Row>
            </RowList>
          </Panel>
        </template>

        <template v-if="resource">
          <Panel ref="resource-panel" :title="resource.name" :note="t(`learning.kind.${resource.kind}`)">
            <template #actions>
              <RowActions
                visible :name="resource.name" :items="[
                  { label: t('learning.editResource'), icon: 'edit', run: () => openResource(resource) },
                  { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeResource(resource!, anchor) },
                ]"
              />
            </template>
            <div><SegmentedControl v-model="resourceStatus" :label="t('learning.stateLabel')" :options="stateOptions" /></div>
            <Facts :items="[{ label: t('learning.notes'), value: resource.notes }, { label: t('learning.application'), value: resource.application }]" />
          </Panel>
          <LibraryActions
            :key="recordKey('learning-resources', resource.id)" :records="records" :today="data.today" :source="{ kind: 'learning', resourceId: resource.id }"
            :actions="data.actions.filter((action) => action.resourceId === resource?.id)" :add-label="t('learning.planAction')"
          />
        </template>

        <Panel v-else-if="direction" :title="direction.name">
          <template #actions>
            <RowActions
              visible :name="direction.name" :items="[
                { label: t('learning.editDirection'), icon: 'edit', run: () => openDirection(direction) },
                { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeDirection(direction!, anchor) },
              ]"
            />
            <AddMenu
              :label="t('learning.addResource')" :items="[
                { label: t('learning.newResource'), icon: 'plus', run: () => openResource() },
                ...(movable?.length ? [{ label: t('learning.moveIn'), icon: 'moveIn' as const, run: () => { moving = true } }] : []),
              ]"
            />
          </template>
          <p v-if="direction.description" class="whitespace-pre-wrap text-muted-foreground">{{ direction.description }}</p>
          <TaskProgress :label="t('learning.directionProgress')" :completed="learned(resources)" :total="resources.length" />
          <div v-if="resources.length" class="grid gap-x-4 gap-y-3 md:grid-cols-3">
            <section
              v-for="state in resourceStates" :key="state" :aria-label="t(`learning.state.${state}`)"
              :class="{ 'max-md:hidden': !resources.some((item) => item.status === state) }"
            >
              <h3 class="mb-1 text-caption text-muted-foreground">{{ t(`learning.state.${state}`) }}</h3>
              <RowList>
                <Row
                  v-for="item in resources.filter(({ status }) => status === state)" :key="recordKey('learning-resources', item.id)" :title="item.name" :done="state === 'completed'"
                  :to="{ name: 'learning', query: { resource: item.id } }"
                ><template #meta><span>{{ t(`learning.kind.${item.kind}`) }}</span></template></Row>
              </RowList>
              <p v-if="!resources.some((item) => item.status === state)" class="py-1 text-faint-foreground">{{ t('learning.emptyState') }}</p>
            </section>
          </div>
          <EmptyState v-else icon="book" :title="t('learning.noResources')" :description="t('learning.noResourcesHint')">
            <Button icon="plus" @click="openResource()">{{ t('learning.newResource') }}</Button>
          </EmptyState>
        </Panel>
      </MasterDetail>

      <RecordPicker :open="moving" :title="t('learning.moveIn')" :items="movable" :empty="t('learning.nothingToMove')" @pick="moveHere" @close="moving = false" />
      <FormDialog
        :open="Boolean(directionForm.draft)" :title="t(directionForm.draft?.id ? 'learning.editDirection' : 'learning.newDirection')" :submit-label="t('learning.saveDirection')"
        :error="directionForm.error" @submit="submitDirection" @close="directionForm.close()"
      >
        <template v-if="directionForm.draft">
          <Field :label="t('learning.directionName')"><Input v-model="directionForm.draft.name" maxlength="200" required autofocus /></Field>
          <Field :label="t('learning.directionNote')" optional><Textarea v-model="directionForm.draft.description" rows="2" maxlength="2000" /></Field>
        </template>
      </FormDialog>
      <FormDialog
        :open="Boolean(resourceForm.draft)" :title="t(resourceForm.draft?.id ? 'learning.editResource' : 'learning.newResource')" :submit-label="t('learning.saveResource')"
        :error="resourceForm.error" @submit="submitResource" @close="resourceForm.close()"
      >
        <template v-if="resourceForm.draft">
          <Field :label="t('learning.resourceName')"><Input v-model="resourceForm.draft.name" maxlength="200" required autofocus /></Field>
          <Field :label="t('learning.kindLabel')" group><SegmentedControl v-model="resourceForm.draft.kind" :label="t('learning.kindLabel')" :options="kindOptions" /></Field>
          <Field :label="t('learning.stateLabel')" group><SegmentedControl v-model="resourceForm.draft.status" :label="t('learning.stateLabel')" :options="stateOptions" /></Field>
          <Field v-if="data.directions.length > 1" :label="t('learning.direction')">
            <Select v-model="resourceForm.draft.directionId" :options="data.directions.map(({ id, name }) => ({ value: id, label: name }))" />
          </Field>
          <Field :label="t('learning.notes')" optional><Textarea v-model="resourceForm.draft.notes" rows="4" maxlength="8000" /></Field>
          <Field :label="t('learning.application')" optional><Textarea v-model="resourceForm.draft.application" rows="3" maxlength="8000" /></Field>
        </template>
      </FormDialog>
    </template>
  </AsyncContent>
</template>

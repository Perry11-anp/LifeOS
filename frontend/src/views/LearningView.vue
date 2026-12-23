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
import { useRecords } from '@/composables/records'
import { focusInitialDashboardRecord } from '@/home-source'
import { t } from '@/i18n'
import { moveLearningResource, readLearning, resourceKinds, resourceStates, saveCollection, saveResource, setResourceStatus } from '@/library'
import type { Collection, LearningResource } from '@/library'

const route = useRoute()
const router = useRouter()
const resourcePanel = useTemplateRef<{ $el: HTMLElement }>('resource-panel')
focusInitialDashboardRecord(() => resourcePanel.value?.$el.querySelector('h2') ?? null)
const { data, loadError, formError, saving, load, save, change } = useRecords(readLearning)

const resource = computed(() => data.value?.resources.find((item) => String(item.id) === route.query.resource))
const chosen = computed(() => data.value?.directions.find((item) =>
  resource.value ? item.id === resource.value.directionId : String(item.id) === route.query.direction))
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

const directionForm = ref<Omit<Collection, 'id'> & { id?: number }>()
const resourceForm = ref<Omit<LearningResource, 'id'> & { id?: number }>()
const moving = ref(false)
watch(() => route.query, () => {
  directionForm.value = undefined
  resourceForm.value = undefined
  moving.value = false
})

function openDirection(item?: Collection) {
  directionForm.value = { id: item?.id, name: item?.name ?? '', description: item?.description ?? '' }
  formError.value = ''
}

function openResource(item?: LearningResource) {
  if (!direction.value) return
  resourceForm.value = {
    id: item?.id, directionId: direction.value.id, name: item?.name ?? '', kind: item?.kind ?? 'book',
    status: item?.status ?? 'planned', notes: item?.notes ?? '', application: item?.application ?? '',
  }
  formError.value = ''
}

function submitDirection() {
  const { id, ...values } = directionForm.value!
  void save(async () => {
    const item = await saveCollection('learning-directions', values, id)
    directionForm.value = undefined
    await router.replace({ name: 'learning', query: { direction: item.id } })
  })
}

function submitResource() {
  const { id, ...values } = resourceForm.value!
  void save(async () => {
    const item = await saveResource(values, id)
    resourceForm.value = undefined
    await router.replace({ name: 'learning', query: id ? { resource: item.id } : { direction: item.directionId } })
  })
}

function moveHere(id: number) {
  const directionId = direction.value!.id
  void save(async () => {
    await moveLearningResource(id, directionId)
    moving.value = false
  })
}

async function removeDirection(item: Collection, anchor: HTMLElement) {
  const along = inDirection(item.id).length
  if (!await confirmDelete({
    name: item.name, description: t('learning.deleteDirectionNote'), anchor, record: { resource: 'learning-directions', id: item.id },
    details: along ? [t('learning.resourceCount', { n: along })] : undefined,
  })) return
  if (chosen.value?.id === item.id) await router.replace({ name: 'learning' })
  await load()
}

async function removeResource(item: LearningResource, anchor: HTMLElement) {
  if (!await confirmDelete({
    name: item.name, description: t('learning.deleteResourceNote'), anchor, record: { resource: 'learning-resources', id: item.id },
  })) return
  if (resource.value?.id === item.id) await router.replace({ name: 'learning', query: { direction: item.directionId } })
  await load()
}
</script>

<template>
  <PageHeader :title="t('nav.learning')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load">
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
                v-for="item in data.directions" :key="item.id" :title="item.name" :to="{ name: 'learning', query: { direction: item.id } }" :current="item.id === direction?.id && !isCompact"
              ><template #meta><span>{{ t('learning.resourceCount', { n: inDirection(item.id).length }) }}</span></template></Row>
            </RowList>
          </Panel>
        </template>

        <template v-if="resource">
          <Panel ref="resource-panel" :title="resource.name" :note="t(`learning.kind.${resource.kind}`)">
            <template #actions>
              <RowActions
                visible :name="resource.name" :disabled="saving" :items="[
                  { label: t('learning.editResource'), icon: 'edit', run: () => openResource(resource) },
                  { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeResource(resource!, anchor) },
                ]"
              />
            </template>
            <div>
              <SegmentedControl
                :label="t('learning.stateLabel')" :options="stateOptions" :model-value="resource.status"
                @update:model-value="change(() => setResourceStatus(resource!.id, $event))"
              />
            </div>
            <Facts :items="[{ label: t('learning.notes'), value: resource.notes }, { label: t('learning.application'), value: resource.application }]" />
          </Panel>
          <LibraryActions
            :key="resource.id" :today="data.today" :source="{ kind: 'learning', resourceId: resource.id }"
            :actions="data.actions.filter((action) => action.resourceId === resource?.id)" :add-label="t('learning.planAction')" @updated="load"
          />
        </template>

        <Panel v-else-if="direction" :title="direction.name">
          <template #actions>
            <RowActions
              visible :name="direction.name" :disabled="saving" :items="[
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
              <h3 class="mb-0.5 text-caption text-muted-foreground">{{ t(`learning.state.${state}`) }}</h3>
              <RowList>
                <Row
                  v-for="item in resources.filter(({ status }) => status === state)" :key="item.id" :title="item.name" :done="state === 'completed'"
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

      <RecordPicker :open="moving" :title="t('learning.moveIn')" :items="movable" :empty="t('learning.nothingToMove')" :busy="saving" :error="formError" @pick="moveHere" @close="moving = false" />
      <FormDialog
        :open="Boolean(directionForm)" :title="t(directionForm?.id ? 'learning.editDirection' : 'learning.newDirection')" :submit-label="t('learning.saveDirection')"
        :busy="saving" :error="formError" @submit="submitDirection" @close="directionForm = undefined"
      >
        <template v-if="directionForm">
          <Field :label="t('learning.directionName')"><Input v-model="directionForm.name" maxlength="200" required autofocus /></Field>
          <Field :label="t('learning.directionNote')" optional><Textarea v-model="directionForm.description" rows="2" maxlength="2000" /></Field>
        </template>
      </FormDialog>
      <FormDialog
        :open="Boolean(resourceForm)" :title="t(resourceForm?.id ? 'learning.editResource' : 'learning.newResource')" :submit-label="t('learning.saveResource')"
        :busy="saving" :error="formError" @submit="submitResource" @close="resourceForm = undefined"
      >
        <template v-if="resourceForm">
          <Field :label="t('learning.resourceName')"><Input v-model="resourceForm.name" maxlength="200" required autofocus /></Field>
          <Field :label="t('learning.kindLabel')" group><SegmentedControl v-model="resourceForm.kind" :label="t('learning.kindLabel')" :options="kindOptions" /></Field>
          <Field :label="t('learning.stateLabel')" group><SegmentedControl v-model="resourceForm.status" :label="t('learning.stateLabel')" :options="stateOptions" /></Field>
          <Field v-if="data.directions.length > 1" :label="t('learning.direction')">
            <Select v-model="resourceForm.directionId" :options="data.directions.map(({ id, name }) => ({ value: id, label: name }))" />
          </Field>
          <Field :label="t('learning.notes')" optional><Textarea v-model="resourceForm.notes" rows="4" maxlength="8000" /></Field>
          <Field :label="t('learning.application')" optional><Textarea v-model="resourceForm.application" rows="3" maxlength="8000" /></Field>
        </template>
      </FormDialog>
    </template>
  </AsyncContent>
</template>

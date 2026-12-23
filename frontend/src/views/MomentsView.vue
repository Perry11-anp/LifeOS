<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddMenu from '@/components/AddMenu.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button, TextLink } from '@/components/ui/button'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { EmptyState } from '@/components/ui/empty-state'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { Row, RowActions } from '@/components/ui/row'
import { Select } from '@/components/ui/select'
import { confirmDelete } from '@/composables/delete'
import { drop, put, useForm, useRecords } from '@/composables/records'
import { t } from '@/i18n'
import { formatDate, formatYear } from '@/i18n/format'
import { readMoments, saveMoment } from '@/library'
import type { Moment } from '@/library'
import { newId, recordKey, sameRecord } from '@/new-records'
import { useQuickCreate } from '@/quick-create'
import { recordShortcuts } from '@/shortcuts'

const route = useRoute()
const router = useRouter()
const { data, loadError, load, apply } = useRecords(readMoments)

const selectedYear = ref<number | null>(null)
const years = computed(() => [...new Set(data.value?.moments.map(({ year }) => year) ?? [])])
const timeline = computed(() => years.value.filter((year) => !selectedYear.value || selectedYear.value === year))
const yearOptions = computed(() => [
  { value: null, label: t('moments.allYears') },
  ...years.value.map((year) => ({ value: year, label: formatYear(year) })),
])
const linkedMoment = computed(() => data.value?.moments.find((record) => sameRecord(record.id, route.query.moment)))
watch([() => Boolean(data.value), () => route.query.year], ([, query]) => {
  if (typeof query === 'string' && years.value.includes(Number(query))) selectedYear.value = Number(query)
}, { immediate: true })
watch(linkedMoment, async (record) => {
  if (!record) return
  selectedYear.value = record.year
  await nextTick()
  document.getElementById(`moment-${record.id}`)?.focus()
}, { immediate: true })

const form = useForm<{ id?: number; title: string; year: number; date: string; significance: string; goalId: number | null }>()
const originalGoalId = computed(() => data.value?.moments.find((record) => record.id === form.draft?.id)?.goalId)
const goalOptions = computed(() => [
  { value: null, label: t('common.none') },
  ...(data.value?.goals.filter((goal) => goal.completed || goal.id === originalGoalId.value) ?? []).map((goal) => ({
    value: goal.id, group: formatYear(goal.year), label: goal.completed ? goal.title : t('moments.reopenedGoal', { title: goal.title }),
  })),
])

// A goal of the annual plan that is done sent the user here to keep it as a moment.
const linkedGoal = computed(() => data.value?.goals.find((goal) => goal.completed && sameRecord(goal.id, route.query.goal)))

function openMoment(record?: Moment) {
  const goal = linkedGoal.value
  form.open({
    id: record?.id, title: record?.title ?? goal?.title ?? '',
    year: record?.year ?? Number(data.value?.today.slice(0, 4)), date: record?.date ?? '',
    significance: record?.significance ?? '', goalId: record ? record.goalId : goal?.id ?? null,
  })
}
watch(() => linkedGoal.value?.id, (id) => {
  if (id && !form.draft) openMoment()
}, { immediate: true })
useQuickCreate('moments', () => Boolean(data.value && !loadError.value), () => openMoment())

const newestMoment = ({ year, date }: Moment) => `${String(year).padStart(4, '0')} ${date ?? ''}`

async function closeForm() {
  form.close()
  if (route.query.goal) await router.replace({ name: 'moments' })
}

function submitMoment() {
  const { id = newId(), date, goalId, ...rest } = form.draft!
  const values = { ...rest, year: date ? Number(date.slice(0, 4)) : Number(rest.year), date: date || null }
  // The goal it had is not sent again: opened again since, it could no longer be chosen.
  const sentGoal = goalId === originalGoalId.value ? undefined : goalId
  void form.send(() => apply(() => saveMoment({ ...values, goalId: sentGoal }, id), ({ moments }) => put(moments, { id, goalId, ...values }, newestMoment)))
  if (selectedYear.value) selectedYear.value = values.year
  void closeForm()
}

async function remove(record: Moment, anchor: HTMLElement) {
  if (!await confirmDelete({ name: record.title, anchor, record: { resource: 'moments', id: record.id } })) return
  if (String(record.id) === route.query.moment) await router.replace({ name: 'moments' })
  await load(({ moments }) => drop(moments, record.id))
  if (selectedYear.value && !years.value.includes(selectedYear.value)) selectedYear.value = null
}
</script>

<template>
  <PageHeader :title="t('nav.moments')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <template v-if="data">
      <Panel :title="t('moments.timeline')">
        <template #actions>
          <span v-if="years.length > 1" class="glass rounded-full"><Select v-model="selectedYear" plain :label="t('moments.filterYear')" :options="yearOptions" /></span>
          <AddMenu :label="t('moments.new')" :items="[{ label: t('moments.new'), run: () => openMoment() }]" />
        </template>
        <EmptyState v-if="!years.length" icon="star" :title="t('moments.none')" :description="t('moments.noneHint')">
          <Button variant="primary" icon="plus" @click="openMoment()">{{ t('moments.new') }}</Button>
        </EmptyState>
        <!-- The line of time runs through the dots of the moments, past every year. -->
        <div v-else class="relative before:absolute before:inset-y-2 before:left-1 before:w-px before:bg-border-strong md:before:left-[126px]">
          <section v-for="year in timeline" :key="year" class="grid gap-x-4 max-md:not-first:pt-2 md:grid-cols-[96px_minmax(0,1fr)]" :aria-label="formatYear(year)">
            <h3 class="py-1 text-heading text-primary-ink tabular-nums max-md:pl-4">{{ year }}</h3>
            <ul class="pl-4">
              <Row
                v-for="record in data.moments.filter((item) => item.year === year)" :id="`moment-${record.id}`" :key="recordKey('moments', record.id)" :title="record.title" tabindex="-1"
                :current="record.id === linkedMoment?.id"
                class="before:absolute before:top-3 before:left-[calc(var(--row-bleed)-24px+1px)] before:size-2 before:rounded-full before:border-2 before:border-card before:bg-primary-ink before:content-['']"
              >
                <template #meta><time v-if="record.date" :datetime="record.date">{{ formatDate(record.date) }}</time><span v-else>{{ t('moments.onlyYear') }}</span></template>
                <template #actions>
                  <RowActions
                    :name="record.title" :items="[
                      { label: t('common.edit'), icon: 'edit', run: () => openMoment(record) },
                      { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void remove(record, anchor) },
                    ]"
                  />
                </template>
                <template v-if="record.significance || record.goalId" #default>
                  <p v-if="record.significance" class="whitespace-pre-wrap text-muted-foreground">{{ record.significance }}</p>
                  <TextLink
                    v-for="goal in data.goals.filter((item) => item.id === record.goalId)" :key="goal.id" icon="target" :to="{ name: 'annual-plan', query: { year: goal.year, goal: goal.id } }"
                  >{{ goal.title }}</TextLink>
                </template>
              </Row>
            </ul>
          </section>
        </div>
      </Panel>
      <FormDialog
        :open="Boolean(form.draft)" :title="t(form.draft?.id ? 'moments.edit' : 'moments.new')" :submit-label="t('moments.save')"
        :error="form.error" @submit="submitMoment" @close="closeForm"
      >
        <template v-if="form.draft">
          <Field :label="t('moments.name')"><Input v-model="form.draft.title" maxlength="200" required autofocus /></Field>
          <div class="grid gap-3 md:grid-cols-2">
            <Field :label="t('moments.date')" optional :hint="t('moments.dateHint')"><DatePicker v-model="form.draft.date" :shortcuts="recordShortcuts()" /></Field>
            <!-- The day knows its year; without a day the year alone is enough. -->
            <Field v-if="!form.draft.date" :label="t('moments.year')"><Input v-model="form.draft.year" type="number" min="1" max="9999" required inputmode="numeric" /></Field>
          </div>
          <Field :label="t('moments.significance')" optional><Textarea v-model="form.draft.significance" rows="4" maxlength="8000" /></Field>
          <Field v-if="goalOptions.length > 1" :label="t('moments.goal')" optional><Select v-model="form.draft.goalId" :options="goalOptions" /></Field>
        </template>
      </FormDialog>
    </template>
  </AsyncContent>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddMenu from '@/components/AddMenu.vue'
import MasterDetail from '@/components/MasterDetail.vue'
import RecordPicker from '@/components/RecordPicker.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button } from '@/components/ui/button'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { EmptyState } from '@/components/ui/empty-state'
import { Facts } from '@/components/ui/facts'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { TaskProgress } from '@/components/ui/progress'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { toast } from '@/components/ui/toast'
import { confirmDelete } from '@/composables/delete'
import { isCompact } from '@/composables/media'
import { drop, put, useForm, useRecords, watchRecords } from '@/composables/records'
import { t } from '@/i18n'
import { formatDate, formatYear } from '@/i18n/format'
import { newId, recordKey, sameRecord } from '@/new-records'
import { linkAnnualGoal, readPlanning, saveDream } from '@/planning'
import type { Dream, PlanningData } from '@/planning'

const route = useRoute()
const router = useRouter()
const { data, loadError, load, apply, change } = useRecords(() => readPlanning())

const chosen = computed(() => data.value?.dreams.find(({ id }) => sameRecord(id, route.query.dream)))
// Beside the list there is always a dream to look at; alone on a narrow screen the list comes first.
const dream = computed(() => chosen.value ?? (isCompact.value ? undefined : data.value?.dreams[0]))
const goalsOf = (id: number) => data.value?.annualChoices.filter((goal) => goal.dreamId === id) ?? []
const achieved = (goals: PlanningData['annualChoices']) => goals.filter(({ completed }) => completed).length
const goals = computed(() => dream.value ? goalsOf(dream.value.id) : [])
const candidates = computed(() => data.value?.annualChoices.filter((goal) => goal.dreamId !== dream.value?.id).map((goal) => {
  const owner = data.value?.dreams.find(({ id }) => id === goal.dreamId)
  return { id: goal.id, label: goal.title, note: [formatYear(goal.year), owner && t('dreams.ownedBy', { title: owner.title })].filter(Boolean).join(' · ') }
}))

const form = useForm<{ id?: number; title: string; reason: string; criteria: string; targetDate: string }>()
const picking = ref(false)
watchRecords(['dream'], () => {
  form.close()
  picking.value = false
})

function openForm(item?: Dream) {
  form.open({ id: item?.id, title: item?.title ?? '', reason: item?.reason ?? '', criteria: item?.criteria ?? '', targetDate: item?.targetDate ?? '' })
}

function submit() {
  const { id = newId(), title, targetDate, ...rest } = form.draft!
  const values = { ...rest, title: title.trim(), targetDate: targetDate || null }
  void form.send(() => apply(() => saveDream(values, id), ({ dreams }) => put(dreams, { id, ...values })))
  void router.replace({ name: 'dreams', query: { dream: id } })
}

async function remove(item: Dream, anchor: HTMLElement) {
  if (!await confirmDelete({ name: item.title, description: t('dreams.deleteNote'), anchor, record: { resource: 'dreams', id: item.id } })) return
  if (chosen.value?.id === item.id) await router.replace({ name: 'dreams' })
  await load(({ dreams }) => drop(dreams, item.id))
}

function link(id: number, dreamId: number | null) {
  return change(() => linkAnnualGoal(id, dreamId), ({ annualChoices }) => put(annualChoices, { id, dreamId }))
}

function pick(id: number) {
  picking.value = false
  void link(id, dream.value!.id)
}

function unlink({ id, title, dreamId }: PlanningData['annualChoices'][number]) {
  toast(t('action.unlinked', { title }), { action: { label: t('common.undo'), run: () => void link(id, dreamId) } })
  void link(id, null)
}
</script>

<template>
  <PageHeader :title="t('nav.dreams')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <template v-if="data">
      <Panel v-if="!data.dreams.length">
        <EmptyState icon="sparkles" :title="t('dreams.none')" :description="t('dreams.noneHint')">
          <Button variant="primary" icon="plus" @click="openForm()">{{ t('dreams.new') }}</Button>
        </EmptyState>
      </Panel>
      <MasterDetail v-else :open="Boolean(chosen)" :back="{ name: 'dreams' }" :back-label="t('dreams.list')">
        <template #list>
          <Panel :title="t('dreams.list')">
            <template #actions><AddMenu :label="t('dreams.new')" :items="[{ label: t('dreams.new'), run: () => openForm() }]" /></template>
            <RowList>
              <Row v-for="item in data.dreams" :key="recordKey('dreams', item.id)" :title="item.title" :to="{ name: 'dreams', query: { dream: item.id } }" :current="item.id === dream?.id && !isCompact">
                <template #meta>
                  <span>{{ goalsOf(item.id).length ? t('dreams.goalCount', { completed: achieved(goalsOf(item.id)), total: goalsOf(item.id).length }) : t('dreams.noGoals') }}</span>
                  <time v-if="item.targetDate" :datetime="item.targetDate">{{ t('dreams.until', { date: formatDate(item.targetDate) }) }}</time>
                </template>
              </Row>
            </RowList>
          </Panel>
        </template>
        <template v-if="dream">
          <Panel :title="dream.title">
            <template #actions>
              <RowActions
                visible :name="dream.title" :items="[
                  { label: t('dreams.edit'), icon: 'edit', run: () => openForm(dream) },
                  { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void remove(dream!, anchor) },
                ]"
              />
            </template>
            <Facts
              :items="[
                { label: t('dreams.reason'), value: dream.reason }, { label: t('dreams.criteria'), value: dream.criteria },
                { label: t('dreams.targetDate'), value: dream.targetDate && formatDate(dream.targetDate) },
              ]"
            />
          </Panel>
          <Panel :title="t('dreams.goals')">
            <template #actions>
              <AddMenu
                :label="t('dreams.addGoal')" :items="[
                  { label: t('dreams.newGoal'), icon: 'plus', run: () => void router.push({ name: 'annual-plan', query: { dream: dream!.id, new: 'goal' } }) },
                  ...(candidates?.length ? [{ label: t('dreams.linkGoal'), icon: 'link' as const, run: () => { picking = true } }] : []),
                ]"
              />
            </template>
            <TaskProgress :label="t('dreams.progress')" :completed="achieved(goals)" :total="goals.length" />
            <RowList v-if="goals.length">
              <Row v-for="item in goals" :key="item.id" :title="item.title" :done="item.completed" :to="{ name: 'annual-plan', query: { year: item.year, goal: item.id } }">
                <template #meta><span>{{ formatYear(item.year) }}</span><span>{{ t(item.completed ? 'plan.done' : 'plan.ongoing') }}</span></template>
                <template #actions><RowActions :name="item.title" :items="[{ label: t('action.unlink'), icon: 'unlink', run: () => unlink(item) }]" /></template>
              </Row>
            </RowList>
            <EmptyState v-else size="sm" :title="t('dreams.noGoals')" />
          </Panel>
        </template>
      </MasterDetail>

      <RecordPicker :open="picking" :title="t('dreams.linkGoal')" :items="candidates" :empty="t('dreams.noGoalToLink')" @pick="pick" @close="picking = false" />
      <FormDialog
        :open="Boolean(form.draft)" :title="t(form.draft?.id ? 'dreams.edit' : 'dreams.new')" :submit-label="t('dreams.save')" :error="form.error" @submit="submit" @close="form.close()"
      >
        <template v-if="form.draft">
          <Field :label="t('dreams.name')"><Input v-model="form.draft.title" maxlength="200" required autofocus /></Field>
          <Field :label="t('dreams.reason')" optional><Textarea v-model="form.draft.reason" rows="3" maxlength="2000" /></Field>
          <Field :label="t('dreams.criteria')" optional><Textarea v-model="form.draft.criteria" rows="3" maxlength="2000" /></Field>
          <Field :label="t('dreams.targetDate')" optional><DatePicker v-model="form.draft.targetDate" /></Field>
        </template>
      </FormDialog>
    </template>
  </AsyncContent>
</template>

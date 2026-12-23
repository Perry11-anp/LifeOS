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
import { useRecords } from '@/composables/records'
import { t } from '@/i18n'
import { formatDate, formatYear } from '@/i18n/format'
import { linkAnnualGoal, readPlanning, saveDream } from '@/planning'
import type { Dream, PlanningData } from '@/planning'

const route = useRoute()
const router = useRouter()
const { data, loadError, formError, saving, load, save, change } = useRecords(() => readPlanning())

const chosen = computed(() => data.value?.dreams.find(({ id }) => id === Number(route.query.dream)))
// Beside the list there is always a dream to look at; alone on a narrow screen the list comes first.
const dream = computed(() => chosen.value ?? (isCompact.value ? undefined : data.value?.dreams[0]))
const goalsOf = (id: number) => data.value?.annualChoices.filter((goal) => goal.dreamId === id) ?? []
const achieved = (goals: PlanningData['annualChoices']) => goals.filter(({ completed }) => completed).length
const goals = computed(() => dream.value ? goalsOf(dream.value.id) : [])
const candidates = computed(() => data.value?.annualChoices.filter((goal) => goal.dreamId !== dream.value?.id).map((goal) => {
  const owner = data.value?.dreams.find(({ id }) => id === goal.dreamId)
  return { id: goal.id, label: goal.title, note: [formatYear(goal.year), owner && t('dreams.ownedBy', { title: owner.title })].filter(Boolean).join(' · ') }
}))

const form = ref<{ id?: number; title: string; reason: string; criteria: string; targetDate: string }>()
const picking = ref(false)
watch(() => route.query.dream, () => {
  form.value = undefined
  picking.value = false
})

function openForm(item?: Dream) {
  form.value = { id: item?.id, title: item?.title ?? '', reason: item?.reason ?? '', criteria: item?.criteria ?? '', targetDate: item?.targetDate ?? '' }
  formError.value = ''
}

function submit() {
  const { id, title, targetDate, ...values } = form.value!
  void save(async () => {
    const saved = await saveDream({ ...values, title: title.trim(), targetDate: targetDate || null }, id)
    form.value = undefined
    await router.replace({ name: 'dreams', query: { dream: saved.id } })
  })
}

async function remove(item: Dream, anchor: HTMLElement) {
  if (!await confirmDelete({ name: item.title, description: t('dreams.deleteNote'), anchor, record: { resource: 'dreams', id: item.id } })) return
  if (chosen.value?.id === item.id) await router.replace({ name: 'dreams' })
  await load()
}

function link(id: number) {
  const dreamId = dream.value!.id
  void save(async () => {
    await linkAnnualGoal(id, dreamId)
    picking.value = false
  })
}

async function unlink({ id, title, dreamId }: PlanningData['annualChoices'][number]) {
  if (await change(() => linkAnnualGoal(id, null))) toast(t('action.unlinked', { title }), {
    action: { label: t('common.undo'), run: () => void change(() => linkAnnualGoal(id, dreamId)) },
  })
}
</script>

<template>
  <PageHeader :title="t('nav.dreams')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load">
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
              <Row v-for="item in data.dreams" :key="item.id" :title="item.title" :to="{ name: 'dreams', query: { dream: item.id } }" :current="item.id === dream?.id && !isCompact">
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
                visible :name="dream.title" :disabled="saving" :items="[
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
                <template #actions><RowActions :name="item.title" :disabled="saving" :items="[{ label: t('action.unlink'), icon: 'unlink', run: () => void unlink(item) }]" /></template>
              </Row>
            </RowList>
            <EmptyState v-else size="sm" :title="t('dreams.noGoals')" />
          </Panel>
        </template>
      </MasterDetail>

      <RecordPicker :open="picking" :title="t('dreams.linkGoal')" :items="candidates" :empty="t('dreams.noGoalToLink')" :busy="saving" :error="formError" @pick="link" @close="picking = false" />
      <FormDialog
        :open="Boolean(form)" :title="t(form?.id ? 'dreams.edit' : 'dreams.new')" :submit-label="t('dreams.save')" :busy="saving" :error="formError" @submit="submit" @close="form = undefined"
      >
        <template v-if="form">
          <Field :label="t('dreams.name')"><Input v-model="form.title" maxlength="200" required autofocus /></Field>
          <Field :label="t('dreams.reason')" optional><Textarea v-model="form.reason" rows="3" maxlength="2000" /></Field>
          <Field :label="t('dreams.criteria')" optional><Textarea v-model="form.criteria" rows="3" maxlength="2000" /></Field>
          <Field :label="t('dreams.targetDate')" optional><DatePicker v-model="form.targetDate" /></Field>
        </template>
      </FormDialog>
    </template>
  </AsyncContent>
</template>

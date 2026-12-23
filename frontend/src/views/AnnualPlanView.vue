<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddMenu from '@/components/AddMenu.vue'
import MasterDetail from '@/components/MasterDetail.vue'
import AnnualGoalForm from '@/components/planning/AnnualGoalForm.vue'
import GoalMoments from '@/components/planning/GoalMoments.vue'
import { annualGoalDraft, annualGoalFrom, monthOfYear } from '@/components/planning/goal-forms'
import type { AnnualGoalDraft, MonthGoalDraft } from '@/components/planning/goal-forms'
import MonthGoalForm from '@/components/planning/MonthGoalForm.vue'
import MonthPlan from '@/components/planning/MonthPlan.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button, TextLink } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { EmptyState } from '@/components/ui/empty-state'
import { Facts } from '@/components/ui/facts'
import { Icon } from '@/components/ui/icon'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { PeriodNav } from '@/components/ui/period-nav'
import { Progress, TaskProgress } from '@/components/ui/progress'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { Select } from '@/components/ui/select'
import { confirmDelete } from '@/composables/delete'
import { isCompact } from '@/composables/media'
import { drop, put, useForm, useRecords, watchRecords } from '@/composables/records'
import { focusInitialDashboardRecord } from '@/home-source'
import { t } from '@/i18n'
import { formatNumber, formatYear, monthName } from '@/i18n/format'
import { newId, recordKey, sameRecord } from '@/new-records'
import { annualPlanCards, readPlanning, saveAnnualGoal, saveMonthGoal } from '@/planning'
import type { AnnualGoal, MonthGoal, PlanningData } from '@/planning'
import { useQuickCreate } from '@/quick-create'

const route = useRoute()
const router = useRouter()
const requestedYear = computed(() => {
  const year = Number(route.query.year)
  return Number.isInteger(year) && year >= 1 && year <= 9999 ? year : undefined
})
const records = useRecords(() => readPlanning(requestedYear.value))
const { data, loadError, load, apply, change } = records
watch(requestedYear, () => load())

const year = computed(() => requestedYear.value ?? (data.value ? Number(data.value.today.slice(0, 4)) : 0))
const yearOptions = computed(() => [...new Set([...data.value?.years ?? [], year.value])].sort((a, b) => b - a).map((value) => ({ value, label: formatYear(value) })))
function showYear(value?: number) {
  void router.push({ name: 'annual-plan', query: { year: value } })
}

// ---------- What is being looked at ----------
const cards = computed(() => data.value ? annualPlanCards(data.value) : [])
const chosen = computed(() => {
  const goalId = data.value?.monthGoals.find(({ id }) => sameRecord(id, route.query.month))?.annualGoalId ?? route.query.goal
  return cards.value.find(({ goal }) => sameRecord(goal.id, goalId))
})
// Beside the list there is always a goal to look at; alone on a narrow screen the list comes first.
const card = computed(() => chosen.value ?? (isCompact.value ? undefined : cards.value[0]))
const goal = computed(() => card.value?.goal)
const goalDone = computed({
  get: () => goal.value!.completed,
  set: (completed) => {
    const after = { ...goal.value!, completed }
    void change(() => saveAnnualGoal({ completed }, after.id), (all) => putGoal(all, after))
  },
})
// Without a choice the month being lived is open, or the next one that has a goal.
const openMonth = computed(() => {
  const months = card.value?.months ?? []
  const now = data.value?.today.slice(0, 7) ?? ''
  return months.find(({ month }) => sameRecord(month.id, route.query.month))
    ?? months.find(({ month }) => month.month >= now) ?? months[months.length - 1]
})
const currentAction = computed(() => openMonth.value?.actions.find(({ id }) => sameRecord(id, route.query.action))?.id)

const monthList = useTemplateRef('month-list')
focusInitialDashboardRecord(() => route.query.month && !currentAction.value && openMonth.value ? monthList.value?.$el.querySelector('[aria-expanded="true"]') ?? null : null)
watch(currentAction, async (id) => {
  if (!id) return
  await nextTick()
  document.getElementById(`annual-action-${id}`)?.scrollIntoView({ block: 'center' })
}, { flush: 'post', immediate: true })

function goalLink(item: AnnualGoal, month?: number) {
  return { name: 'annual-plan', query: { year: item.year, goal: item.id, month } }
}
function outcome({ target, achieved, unit, completed }: AnnualGoal) {
  return target === null ? t(completed ? 'plan.done' : 'plan.ongoing') : `${formatNumber(achieved ?? 0)}/${formatNumber(target)} ${unit ?? ''}`.trim()
}

// ---------- Forms ----------
const goalForm = useForm<AnnualGoalDraft>()
const monthForm = useForm<MonthGoalDraft>()
watchRecords(['year', 'goal', 'month'], () => {
  goalForm.close()
  monthForm.close()
})
// A dream sends the user here to plan a goal for it.
watch([() => data.value, () => route.query.new], ([loaded, query]) => {
  if (!loaded || query !== 'goal') return
  goalForm.open(annualGoalDraft(undefined, loaded.dreams.find(({ id }) => sameRecord(id, route.query.dream))?.id))
  void router.replace({ name: 'annual-plan', query: { ...route.query, new: undefined, dream: undefined } })
}, { immediate: true })
useQuickCreate('annual-plan', () => Boolean(data.value && !loadError.value), () => goalForm.open(annualGoalDraft()))

/** Shows a goal as it becomes, also among the goals of all years. The page may have gone on to another year. */
function putGoal({ year: shown, annualGoals, annualChoices }: PlanningData, after: AnnualGoal) {
  if (after.year === shown) put(annualGoals, after)
  put(annualChoices, after)
}

function submitGoal() {
  const { goal: item } = goalForm.draft!
  const id = item?.id ?? newId()
  const values = annualGoalFrom(goalForm.draft!, data.value!.year)
  if (values.target !== null && !(values.unit && values.target > 0)) {
    goalForm.error = t('plan.numberMissing')
    return
  }
  void goalForm.send(() => apply(() => saveAnnualGoal(values, id), (all) => putGoal(all, { id, ...values })))
  const sameGoal = chosen.value?.goal.id === id
  void router.replace(goalLink({ id, ...values }, sameGoal ? Number(route.query.month) || undefined : undefined))
}

function openMonthForm(item?: MonthGoal) {
  monthForm.open({
    monthGoal: item, annualGoalId: goal.value!.id, month: item?.month ?? monthOfYear(data.value!.year, Number(data.value!.today.slice(5, 7))),
    title: item?.title ?? '', expected: item?.expected ?? '', review: item?.review ?? '',
  })
}

function submitMonth() {
  const { monthGoal, title, ...rest } = monthForm.draft!
  const id = monthGoal?.id ?? newId()
  const values = { ...rest, title: title.trim() }
  void monthForm.send(() => apply(() => saveMonthGoal(values, id), ({ monthGoals }) => put(monthGoals, { id, ...values })))
  void router.replace({ name: 'annual-plan', query: { year: year.value, goal: values.annualGoalId, month: id } })
}

async function removeGoal(item: AnnualGoal, anchor: HTMLElement) {
  const along = card.value?.months.length
  if (!await confirmDelete({
    name: item.title, description: t('plan.deleteGoalNote'), anchor, record: { resource: 'annual-goals', id: item.id },
    details: along ? [t('plan.monthCount', { n: along })] : undefined,
  })) return
  await router.replace({ name: 'annual-plan', query: { year: year.value } })
  await load(({ annualGoals }) => drop(annualGoals, item.id))
}

async function removeMonth(item: MonthGoal, anchor: HTMLElement) {
  if (!await confirmDelete({ name: item.title, description: t('plan.deleteMonthNote'), anchor, record: { resource: 'month-goals', id: item.id } })) return
  await router.replace(goalLink(goal.value!))
  await load(({ monthGoals }) => drop(monthGoals, item.id))
}
</script>

<template>
  <PageHeader :title="t('nav.annual-plan')">
    <PeriodNav
      v-if="data" :label="t('plan.year')" :previous-label="t('date.previousYear')" :next-label="t('date.nextYear')" class="max-md:w-full max-md:justify-between"
      :previous-disabled="year <= 1" :next-disabled="year >= 9999" @previous="showYear(year - 1)" @next="showYear(year + 1)"
    ><Select :model-value="year" plain :label="t('plan.year')" :options="yearOptions" @update:model-value="showYear($event)" /></PeriodNav>
  </PageHeader>
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <div v-if="data" class="transition-opacity" :class="{ 'pointer-events-none opacity-50': data.year !== year }">
      <Panel v-if="!cards.length">
        <EmptyState icon="target" :title="t('plan.none')" :description="t('plan.noneHint')">
          <Button variant="primary" icon="plus" @click="goalForm.open(annualGoalDraft())">{{ t('plan.newGoal') }}</Button>
        </EmptyState>
      </Panel>
      <MasterDetail v-else :open="Boolean(chosen)" :back="{ name: 'annual-plan', query: { year: requestedYear } }" :back-label="t('plan.goals')">
        <template #list>
          <Panel :title="t('plan.goals')">
            <template #actions><AddMenu :label="t('plan.newGoal')" :items="[{ label: t('plan.newGoal'), run: () => goalForm.open(annualGoalDraft()) }]" /></template>
            <TaskProgress :label="t('plan.progress')" :completed="cards.filter((item) => item.goal.completed).length" :total="cards.length" />
            <RowList>
              <Row v-for="{ goal: item } in cards" :key="recordKey('annual-goals', item.id)" :title="item.title" :to="goalLink(item)" :current="item.id === goal?.id && !isCompact" :done="item.completed">
                <template #meta><span v-if="item.priority">{{ item.priority }}</span><span>{{ outcome(item) }}</span></template>
                <Progress v-if="item.target !== null" :label="t('plan.outcome')" :value="item.achieved ?? 0" :max="item.target" :text="outcome(item)" />
              </Row>
            </RowList>
          </Panel>
        </template>

        <template v-if="card && goal">
          <Panel :title="goal.title" :note="goal.priority || undefined">
            <template #actions>
              <RowActions
                visible :name="goal.title" :items="[
                  { label: t('plan.editGoal'), icon: 'edit', run: () => goalForm.open(annualGoalDraft(goal)) },
                  { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeGoal(goal!, anchor) },
                ]"
              />
            </template>
            <div v-if="goal.target !== null" class="grid gap-1">
              <p class="flex justify-between gap-2 text-caption"><span class="font-medium">{{ t('plan.outcome') }}</span><span class="text-muted-foreground tabular-nums">{{ outcome(goal) }}</span></p>
              <Progress :label="t('plan.outcome')" :value="goal.achieved ?? 0" :max="goal.target" :text="outcome(goal)" />
            </div>
            <Checkbox v-else v-model="goalDone" :label="t('plan.markDone')" />
            <TaskProgress :label="t('plan.linkedProgress')" :completed="card.progress.completed" :total="card.progress.total" />
            <Facts :items="[{ label: t('plan.criteria'), value: goal.criteria }, { label: t('plan.stage'), value: goal.progress }]" />
            <div v-if="goal.dreamId"><TextLink icon="sparkles" :to="{ name: 'dreams', query: { dream: goal.dreamId } }">{{ data.dreams.find(({ id }) => id === goal?.dreamId)?.title ?? t('plan.openDream') }}</TextLink></div>
          </Panel>

          <Panel :title="t('plan.months')">
            <template #actions><AddMenu :label="t('plan.newMonth')" :items="[{ label: t('plan.newMonth'), run: () => openMonthForm() }]" /></template>
            <RowList v-if="card.months.length" ref="month-list">
              <template v-for="item in card.months" :key="recordKey('month-goals', item.month.id)">
                <Row :title="item.month.title" :to="goalLink(goal, item.month.id)" :expanded="item === openMonth">
                  <template #leading><Icon name="chevronRight" class="text-faint-foreground transition-[rotate] duration-(--duration)" :class="{ 'rotate-90': item === openMonth }" /></template>
                  <template #meta>
                    <time :datetime="item.month.month">{{ monthName(item.month.month) }}</time>
                    <span v-if="item.progress.total" class="tabular-nums">{{ t('plan.actionCount', item.progress) }}</span>
                  </template>
                  <template #actions>
                    <RowActions
                      :name="item.month.title" :items="[
                        { label: t('plan.editMonth'), icon: 'edit', run: () => openMonthForm(item.month) },
                        { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeMonth(item.month, anchor) },
                      ]"
                    />
                  </template>
                </Row>
                <!-- In line with the title, past the 18px chevron and its 12px gap. -->
                <li v-if="item === openMonth" class="animate-fade-in pt-1 pb-3 pl-5 [--row-bleed:12px]">
                  <MonthPlan :records="records" :card="item" :year="data.year" :today="data.today" :current-action="currentAction" />
                </li>
              </template>
            </RowList>
            <EmptyState v-else size="sm" :title="t('plan.noMonths')"><Button size="sm" icon="plus" @click="openMonthForm()">{{ t('plan.newMonth') }}</Button></EmptyState>
          </Panel>
          <GoalMoments :key="recordKey('annual-goals', goal.id)" :goal="goal" />
        </template>
      </MasterDetail>

      <AnnualGoalForm v-if="goalForm.draft" v-model="goalForm.draft" :dreams="data.dreams" :error="goalForm.error" @submit="submitGoal" @close="goalForm.close()" />
      <MonthGoalForm v-if="monthForm.draft" v-model="monthForm.draft" :goals="data.annualGoals" :year="data.year" :error="monthForm.error" @submit="submitMonth" @close="monthForm.close()" />
    </div>
  </AsyncContent>
</template>

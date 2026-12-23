<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddMenu from '@/components/AddMenu.vue'
import MasterDetail from '@/components/MasterDetail.vue'
import AnnualGoalForm from '@/components/planning/AnnualGoalForm.vue'
import GoalMoments from '@/components/planning/GoalMoments.vue'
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
import { useRecords } from '@/composables/records'
import { focusInitialDashboardRecord } from '@/home-source'
import { t } from '@/i18n'
import { formatNumber, formatYear, monthName } from '@/i18n/format'
import { annualPlanCards, readPlanning, saveAnnualGoal } from '@/planning'
import type { AnnualGoal, MonthGoal } from '@/planning'
import { useQuickCreate } from '@/quick-create'

const route = useRoute()
const router = useRouter()
const requestedYear = computed(() => {
  const year = Number(route.query.year)
  return Number.isInteger(year) && year >= 1 && year <= 9999 ? year : undefined
})
const { data, loadError, saving, load, change } = useRecords(() => readPlanning(requestedYear.value))
watch(requestedYear, load)

const year = computed(() => requestedYear.value ?? (data.value ? Number(data.value.today.slice(0, 4)) : 0))
const yearOptions = computed(() => [...new Set([...data.value?.years ?? [], year.value])].sort((a, b) => b - a).map((value) => ({ value, label: formatYear(value) })))
function showYear(value?: number) {
  void router.push({ name: 'annual-plan', query: { year: value } })
}

// ---------- What is being looked at ----------
const cards = computed(() => data.value ? annualPlanCards(data.value) : [])
const chosen = computed(() => {
  const goalId = data.value?.monthGoals.find(({ id }) => id === Number(route.query.month))?.annualGoalId ?? Number(route.query.goal)
  return cards.value.find(({ goal }) => goal.id === goalId)
})
// Beside the list there is always a goal to look at; alone on a narrow screen the list comes first.
const card = computed(() => chosen.value ?? (isCompact.value ? undefined : cards.value[0]))
const goal = computed(() => card.value?.goal)
// Without a choice the month being lived is open, or the next one that has a goal.
const openMonth = computed(() => {
  const months = card.value?.months ?? []
  const now = data.value?.today.slice(0, 7) ?? ''
  return months.find(({ month }) => month.id === Number(route.query.month))
    ?? months.find(({ month }) => month.month >= now) ?? months[months.length - 1]
})
const currentAction = computed(() => openMonth.value?.actions.find(({ id }) => id === Number(route.query.action))?.id)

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
const goalForm = ref<{ goal?: AnnualGoal; dreamId?: number }>()
const monthForm = ref<{ monthGoal?: MonthGoal }>()
watch([() => route.query.year, () => route.query.goal, () => route.query.month], () => {
  goalForm.value = undefined
  monthForm.value = undefined
})
// A dream sends the user here to plan a goal for it.
watch([() => data.value, () => route.query.new], ([loaded, query]) => {
  if (loaded && query === 'goal' && !goalForm.value) goalForm.value = { dreamId: loaded.dreams.find(({ id }) => id === Number(route.query.dream))?.id }
}, { immediate: true })
useQuickCreate('annual-plan', () => Boolean(data.value && !loadError.value), () => { goalForm.value = {} })

async function closeGoalForm() {
  goalForm.value = undefined
  if (route.query.new) await router.replace({ name: 'annual-plan', query: { ...route.query, new: undefined, dream: undefined } })
}

async function goalSaved(saved: AnnualGoal) {
  await closeGoalForm()
  await load()
  await router.replace(goalLink(saved, chosen.value?.goal.id === saved.id ? Number(route.query.month) || undefined : undefined))
}

async function monthSaved(saved: MonthGoal) {
  monthForm.value = undefined
  await load()
  await router.replace({ name: 'annual-plan', query: { year: year.value, goal: saved.annualGoalId, month: saved.id } })
}

async function removeGoal(item: AnnualGoal, anchor: HTMLElement) {
  const along = card.value?.months.length
  if (!await confirmDelete({
    name: item.title, description: t('plan.deleteGoalNote'), anchor, record: { resource: 'annual-goals', id: item.id },
    details: along ? [t('plan.monthCount', { n: along })] : undefined,
  })) return
  await router.replace({ name: 'annual-plan', query: { year: year.value } })
  await load()
}

async function removeMonth(item: MonthGoal, anchor: HTMLElement) {
  if (!await confirmDelete({ name: item.title, description: t('plan.deleteMonthNote'), anchor, record: { resource: 'month-goals', id: item.id } })) return
  await router.replace(goalLink(goal.value!))
  await load()
}
</script>

<template>
  <PageHeader :title="t('nav.annual-plan')">
    <PeriodNav
      v-if="data" :label="t('plan.year')" :previous-label="t('date.previousYear')" :next-label="t('date.nextYear')" class="max-md:w-full max-md:justify-between"
      :previous-disabled="year <= 1" :next-disabled="year >= 9999" @previous="showYear(year - 1)" @next="showYear(year + 1)"
    ><Select :model-value="year" plain :label="t('plan.year')" :options="yearOptions" @update:model-value="showYear($event)" /></PeriodNav>
  </PageHeader>
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load">
    <div v-if="data" class="transition-opacity" :class="{ 'pointer-events-none opacity-50': data.year !== year }">
      <Panel v-if="!cards.length">
        <EmptyState icon="target" :title="t('plan.none')" :description="t('plan.noneHint')">
          <Button variant="primary" icon="plus" @click="goalForm = {}">{{ t('plan.newGoal') }}</Button>
        </EmptyState>
      </Panel>
      <MasterDetail v-else :open="Boolean(chosen)" :back="{ name: 'annual-plan', query: { year: requestedYear } }" :back-label="t('plan.goals')">
        <template #list>
          <Panel :title="t('plan.goals')">
            <template #actions><AddMenu :label="t('plan.newGoal')" :items="[{ label: t('plan.newGoal'), run: () => { goalForm = {} } }]" /></template>
            <TaskProgress :label="t('plan.progress')" :completed="cards.filter((item) => item.goal.completed).length" :total="cards.length" />
            <RowList>
              <Row v-for="{ goal: item } in cards" :key="item.id" :title="item.title" :to="goalLink(item)" :current="item.id === goal?.id && !isCompact" :done="item.completed">
                <template #meta><span v-if="item.priority">{{ item.priority }}</span><span>{{ outcome(item) }}</span></template>
                <Progress v-if="item.target !== null" class="my-0.5" :label="t('plan.outcome')" :value="item.achieved ?? 0" :max="item.target" :text="outcome(item)" />
              </Row>
            </RowList>
          </Panel>
        </template>

        <template v-if="card && goal">
          <Panel :title="goal.title" :note="goal.priority || undefined">
            <template #actions>
              <RowActions
                visible :name="goal.title" :disabled="saving" :items="[
                  { label: t('plan.editGoal'), icon: 'edit', run: () => { goalForm = { goal } } },
                  { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeGoal(goal!, anchor) },
                ]"
              />
            </template>
            <div v-if="goal.target !== null" class="grid gap-1">
              <p class="flex justify-between gap-2 text-caption"><span class="font-medium">{{ t('plan.outcome') }}</span><span class="text-muted-foreground tabular-nums">{{ outcome(goal) }}</span></p>
              <Progress :label="t('plan.outcome')" :value="goal.achieved ?? 0" :max="goal.target" :text="outcome(goal)" />
            </div>
            <Checkbox v-else :model-value="goal.completed" :label="t('plan.markDone')" :disabled="saving" @update:model-value="change(() => saveAnnualGoal({ completed: $event }, goal!.id))" />
            <TaskProgress :label="t('plan.linkedProgress')" :completed="card.progress.completed" :total="card.progress.total" />
            <Facts :items="[{ label: t('plan.criteria'), value: goal.criteria }, { label: t('plan.stage'), value: goal.progress }]" />
            <div v-if="goal.dreamId"><TextLink icon="sparkles" :to="{ name: 'dreams', query: { dream: goal.dreamId } }">{{ data.dreams.find(({ id }) => id === goal?.dreamId)?.title ?? t('plan.openDream') }}</TextLink></div>
          </Panel>

          <Panel :title="t('plan.months')">
            <template #actions><AddMenu :label="t('plan.newMonth')" :items="[{ label: t('plan.newMonth'), run: () => { monthForm = {} } }]" /></template>
            <RowList v-if="card.months.length" ref="month-list">
              <template v-for="item in card.months" :key="item.month.id">
                <Row :title="item.month.title" :to="goalLink(goal, item.month.id)" :expanded="item === openMonth">
                  <template #leading><Icon name="chevronRight" class="my-0.5 text-faint-foreground transition-[rotate] duration-(--duration)" :class="{ 'rotate-90': item === openMonth }" /></template>
                  <template #meta>
                    <time :datetime="item.month.month">{{ monthName(item.month.month) }}</time>
                    <span v-if="item.progress.total" class="tabular-nums">{{ t('plan.actionCount', item.progress) }}</span>
                  </template>
                  <template #actions>
                    <RowActions
                      :name="item.month.title" :disabled="saving" :items="[
                        { label: t('plan.editMonth'), icon: 'edit', run: () => { monthForm = { monthGoal: item.month } } },
                        { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeMonth(item.month, anchor) },
                      ]"
                    />
                  </template>
                </Row>
                <!-- In line with the title, past the 16px chevron and its 12px gap. -->
                <li v-if="item === openMonth" class="animate-fade-in pt-1 pb-3 pl-[28px] [--row-bleed:12px]">
                  <MonthPlan :card="item" :year="data.year" :today="data.today" :current-action="currentAction" @updated="load" />
                </li>
              </template>
            </RowList>
            <EmptyState v-else size="sm" :title="t('plan.noMonths')"><Button size="sm" icon="plus" @click="monthForm = {}">{{ t('plan.newMonth') }}</Button></EmptyState>
          </Panel>
          <GoalMoments :key="goal.id" :goal="goal" />
        </template>
      </MasterDetail>

      <AnnualGoalForm v-if="goalForm" v-bind="goalForm" :year="data.year" :dreams="data.dreams" @saved="goalSaved" @close="closeGoalForm" />
      <MonthGoalForm v-if="monthForm && goal" v-bind="monthForm" :annual-goal-id="goal.id" :goals="data.annualGoals" :year="data.year" :today="data.today" @saved="monthSaved" @close="monthForm = undefined" />
    </div>
  </AsyncContent>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { currentActionLink, request, saveActionLink } from '../../api'
import type { Action } from '../../api'
import ActionLinkPicker from '../../components/ActionLinkPicker.vue'
import AppIcon from '../../components/AppIcon.vue'
import type { CollectionStore, Row } from '../../collection/collection'
import FieldValue from '../../collection/FieldValue.vue'
import { actionDetailLink } from '../../planning'
import type { MonthGoal } from '../../planning'
import AppMenu from '../../ui/AppMenu.vue'
import { confirmDanger } from '../../ui/confirm'
import { focusNearbyWhenGone } from '../../ui/focus'
import { actionsOf, plan, readPlan } from './collection'
import MonthPractice from './MonthPractice.vue'
import PlanActionForm from './PlanActionForm.vue'

// A month goal's daily actions: planned here or linked from the daily list and practice, then corrected, unlinked
// or deleted. Practice is corrected on its own page.
const props = defineProps<{ store: CollectionStore; row: Row }>()
const month = props.row as MonthGoal
const field = props.store.collection.fields.find((item) => item.key === 'actions')!
const actions = computed(() => actionsOf(month.id))
const today = computed(() => plan.value?.today ?? '')
const editing = ref<number | 'new'>()
const error = ref('')

// The plan keeps one copy of each action; it leaves this month once deleted or unlinked.
function changed(action: Action, gone = false) {
  editing.value = undefined
  if (!plan.value) return
  plan.value.actions = plan.value.actions.filter((item) => item.id !== action.id)
  if (!gone && action.monthGoalId && action.scheduled !== false) plan.value.actions.push(action)
}

async function run(work: () => Promise<unknown>) {
  error.value = ''
  const trigger = document.activeElement
  try {
    if (trigger instanceof HTMLElement) focusNearbyWhenGone(trigger)
    await work()
  } catch (cause) {
    error.value = (cause as Error).message
  }
}

const menu = (action: Action) => [
  { label: '编辑行动', run: () => { editing.value = action.id } },
  {
    label: '解除事项关联',
    run: () => void run(async () => changed(await saveActionLink(action.id, { kind: 'temporary' }, currentActionLink(action)))),
  },
  {
    label: '删除行动', danger: true,
    run: () => void run(async () => await confirmDanger({
      title: `删除「${action.title}」？`, details: ['此事项也会从首页对应日期移除。'], action: '删除行动',
      run: () => request(`/api/actions/${action.id}`, '删除失败，请重试。', { method: 'DELETE' }, true),
    }) && changed(action, true)),
  },
]
</script>

<template>
  <div class="month-actions">
    <FieldValue :field="field" :row="row" />
    <ul v-if="actions.length" class="month-action-list">
      <li v-for="action in actions" :key="action.id">
        <PlanActionForm
          v-if="editing === action.id" :month-goal-id="month.id" :default-date="action.date" :action="action"
          @saved="changed" @cancelled="editing = undefined"
        />
        <template v-else>
          <span class="month-action">
            <span :class="{ 'month-action-done': action.completed }">{{ action.title }}</span>
            <span class="month-action-meta">
              <time :datetime="action.date">{{ action.date }}</time> · {{ action.completed ? '已完成' : '待完成' }}
              <template v-if="action.kind === 'practice' && action.result"> · {{ action.result.minutes }} 分钟</template>
            </span>
          </span>
          <RouterLink v-if="action.kind === 'practice'" class="link-action" :to="actionDetailLink(action)!">查看练习</RouterLink>
          <span v-else class="month-action-menu"><AppMenu :label="`「${action.title}」的更多操作`" :items="menu(action)" /></span>
        </template>
      </li>
    </ul>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <PlanActionForm
      v-if="editing === 'new'" :month-goal-id="month.id"
      :default-date="today.startsWith(`${month.month}-`) ? today : `${month.month}-01`"
      @saved="changed" @cancelled="editing = undefined"
    />
    <div class="month-action-tools">
      <button type="button" class="ghost-button" @click="editing = 'new'"><AppIcon name="plus" />安排每日行动</button>
      <RouterLink class="ghost-button" :to="{ name: 'practice', query: { month: month.id, year: plan?.year } }">
        <AppIcon name="calendar" />安排练习
      </RouterLink>
    </div>
    <ActionLinkPicker :source="{ kind: 'plan', sourceId: month.id }" @updated="readPlan" />
    <MonthPractice :month-goal-id="month.id" @changed="changed" />
  </div>
</template>

<style scoped>
.month-actions {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  justify-items: start;
  gap: var(--space-2);
  padding: 5px var(--space-2);
  font-size: var(--text-small);
}

.month-action-list {
  width: 100%;
  padding: 0;
  list-style: none;
}

.month-action-list li {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 40px;
  border-bottom: 1px solid var(--line);
}

.month-action-list li:has(form) {
  display: block;
  padding-block: var(--space-2);
}

.month-action {
  display: grid;
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
}

.month-action-done {
  color: var(--muted);
  text-decoration: line-through;
}

.month-action-meta {
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.month-action-menu {
  opacity: 0;
}

.month-action-list li:focus-within .month-action-menu,
.month-action-menu:has([aria-expanded="true"]) {
  opacity: 1;
}

@media (hover: hover) {
  .month-action-list li:hover .month-action-menu {
    opacity: 1;
  }
}

@media (hover: none) {
  .month-action-menu {
    opacity: 1;
  }
}

.month-action-tools {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
  margin-inline-start: calc(var(--space-2) * -1);
}
</style>

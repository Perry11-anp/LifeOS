<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import AppIcon from '../../components/AppIcon.vue'
import type { CollectionStore, Row } from '../../collection/collection'
import FieldValue from '../../collection/FieldValue.vue'
import { linkAnnualGoal } from '../../planning'
import { goals, goalsOf } from './goals'
import type { GoalChoice } from './goals'

// A dream's annual goals on its page: each opens its goal and can be unlinked; others can be linked or created.
const props = defineProps<{ store: CollectionStore; row: Row }>()
const progress = props.store.collection.fields.find((field) => field.key === 'goals')
const linked = computed(() => goalsOf(props.row.id))
const others = computed(() => goals.value.filter((goal) => goal.dreamId !== props.row.id))
const choice = ref<number | null>(null)
const busy = ref(false)
const error = ref('')

function owner(goal: GoalChoice) {
  const dream = props.store.rows.value.find((item) => item.id === goal.dreamId)
  return dream ? `（当前关联 ${dream.title}）` : ''
}

async function link(goalId: number | null, dreamId: number | null) {
  if (goalId === null || busy.value) return
  busy.value = true
  error.value = ''
  try {
    const saved = await linkAnnualGoal(goalId, dreamId)
    const goal = goals.value.find((item) => item.id === goalId)
    if (goal) goal.dreamId = saved.dreamId
    choice.value = null
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="dream-goals">
    <FieldValue v-if="progress && linked.length" :field="progress" :row="row" />
    <ul v-if="linked.length" class="dream-goal-list">
      <li v-for="goal in linked" :key="goal.id">
        <RouterLink :to="{ name: 'annual-plan', query: { year: goal.year, goal: goal.id } }">
          {{ goal.title }} <span class="dream-goal-meta">{{ goal.year }} 年 · {{ goal.completed ? '已完成' : '进行中' }}</span>
        </RouterLink>
        <button
          class="icon-button" type="button" :disabled="busy" :aria-label="`解除关联：${goal.title}`" data-tooltip="解除关联"
          @click="link(goal.id, null)"
        ><AppIcon name="linkOff" /></button>
      </li>
    </ul>
    <p v-else class="dream-goal-meta">还没有关联年度目标。</p>
    <form v-if="others.length" class="dream-goal-form" @submit.prevent="link(choice, row.id)">
      <select v-model="choice" :disabled="busy" required aria-label="已有年度目标">
        <option :value="null" disabled>选择要关联的目标</option>
        <option v-for="goal in others" :key="goal.id" :value="goal.id">{{ goal.year }} 年 · {{ goal.title }}{{ owner(goal) }}</option>
      </select>
      <button type="submit" class="secondary-button" :disabled="busy">关联已有目标</button>
    </form>
    <RouterLink class="link-action" :to="{ name: 'annual-plan', query: { dream: row.id, new: 'goal' } }">
      <AppIcon name="plus" />为此理想新建年度目标
    </RouterLink>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.dream-goals {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  justify-items: start;
  gap: var(--space-2);
  padding: 5px var(--space-2);
  font-size: var(--text-small);
}

.dream-goal-list {
  display: grid;
  gap: var(--space-1);
  width: 100%;
  padding: 0;
  list-style: none;
}

.dream-goal-list li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0 var(--space-2);
}

.dream-goal-list a {
  color: var(--ink);
  font-weight: 500;
  text-decoration: none;
  overflow-wrap: anywhere;
}

.dream-goal-list .dream-goal-meta {
  margin-inline-start: var(--space-1);
  font-weight: 400;
}

@media (hover: hover) {
  .dream-goal-list a:hover {
    text-decoration: underline;
    text-decoration-color: var(--line-strong);
    text-underline-offset: 3px;
  }
}

.dream-goal-meta {
  color: var(--muted);
}

.dream-goal-form {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  width: 100%;
}

.dream-goal-form select {
  flex: 1 1 14rem;
  min-width: 0;
}
</style>

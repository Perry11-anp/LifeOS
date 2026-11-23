<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { monthGoalLink } from '../../planning'
import type { PlanningData } from '../../planning'

const props = defineProps<{ data: PlanningData }>()
const cards = computed(() => props.data.annualGoals.map((goal) => ({
  goal,
  months: props.data.monthGoals.filter((month) => month.annualGoalId === goal.id).map((month) => {
    const actions = props.data.actions.filter((action) => action.monthGoalId === month.id)
    return { month, actions, completed: actions.filter((action) => action.completed).length }
  }),
})))
</script>

<template>
  <section class="panel planning-panel" aria-label="年度目标看板">
    <h2>年度目标看板</h2>
    <div class="annual-board">
      <article v-for="{ goal, months } in cards" :key="goal.id" class="annual-card" :aria-label="goal.title">
        <h3>
          <RouterLink :to="{ name: 'annual-plan', query: { year: goal.year, goal: goal.id } }" :aria-label="'查看年度目标：' + goal.title">
            {{ goal.title }}
          </RouterLink>
        </h3>
        <p>优先级：{{ goal.priority || '未设置' }}</p>
        <label class="annual-progress">
          年度成果：{{ goal.target === null ? (goal.completed ? '已完成' : '进行中') : `${goal.achieved} / ${goal.target} ${goal.unit}` }}
          <progress :max="goal.target ?? 1" :value="goal.achieved ?? Number(goal.completed)"></progress>
        </label>
        <details v-if="months.length">
          <summary>月计划与每日行动</summary>
          <ul>
            <li v-for="{ month, actions, completed } in months" :key="month.id">
              <RouterLink :to="monthGoalLink(month.id, goal.year)" :aria-label="'查看月计划：' + month.title">
                {{ month.month }} · {{ month.title }}
              </RouterLink>
              <p>行动完成 {{ completed }} / {{ actions.length }}</p>
              <ul v-if="actions.length">
                <li v-for="action in actions" :key="action.id">
                  <RouterLink :to="monthGoalLink(month.id, goal.year, action.id)" :aria-label="'查看每日行动：' + action.title">
                    {{ action.date }} · {{ action.title }}
                  </RouterLink>
                  <span> · {{ action.completed ? '已完成' : '待完成' }}</span>
                </li>
              </ul>
            </li>
          </ul>
        </details>
        <p v-else>还没有月计划。</p>
      </article>
    </div>
  </section>
</template>

<style scoped>
.annual-board {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr));
  gap: 12px;
  margin-top: 16px;
}

.annual-card {
  display: grid;
  align-content: start;
  gap: 8px;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 8px;
  overflow-wrap: anywhere;
}

.annual-card h3 {
  margin: 0;
}

.annual-card li {
  margin-top: 6px;
}

.annual-progress progress {
  display: block;
  width: 100%;
  accent-color: var(--green);
}
</style>

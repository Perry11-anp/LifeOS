<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { monthGoalLink } from '../../planning'
import type { AnnualPlanCard } from '../../planning'
import TaskProgress from '../TaskProgress.vue'

defineProps<{ cards: AnnualPlanCard[] }>()
</script>

<template>
  <section class="panel planning-panel" aria-label="年度目标看板">
    <h2>年度目标看板</h2>
    <div class="annual-board">
      <article v-for="{ goal, months, progress } in cards" :key="goal.id" class="annual-card" :aria-label="goal.title">
        <h3>
          <RouterLink :to="{ name: 'annual-plan', query: { year: goal.year, goal: goal.id } }" :aria-label="'查看年度目标：' + goal.title">
            {{ goal.title }}
          </RouterLink>
        </h3>
        <p>优先级：{{ goal.priority || '未设置' }}</p>
        <label class="annual-progress">
          年度成果：{{ goal.target === null ? (goal.completed ? '已完成' : '进行中') : `${goal.achieved} / ${goal.target} ${goal.unit}` }}
          <progress aria-label="年度成果进度" :max="goal.target ?? 1" :value="goal.achieved ?? Number(goal.completed)"></progress>
        </label>
        <TaskProgress label="关联行动进度" v-bind="progress" unit="项行动" empty="还没有关联行动。" />
        <details v-if="months.length">
          <summary>月计划与每日行动</summary>
          <ul>
            <li v-for="{ month, actions, progress: monthProgress } in months" :key="month.id">
              <RouterLink :to="monthGoalLink(month.id, goal.year)" :aria-label="'查看月计划：' + month.title">
                {{ month.month }} · {{ month.title }}
              </RouterLink>
              <TaskProgress
                class="board-month-progress" label="月目标行动完成进度" v-bind="monthProgress"
                unit="项行动" empty="还没有关联行动。"
              />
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
  gap: var(--space-6);
  margin-top: var(--space-5);
}

.annual-card {
  display: grid;
  align-content: start;
  gap: var(--space-2);
  padding: 0;
  border: 0;
  background: transparent;
  overflow-wrap: anywhere;
}

.annual-card h3 {
  margin: 0;
  font-size: var(--text-small);
}

.annual-card li {
  margin-top: var(--space-1);
}

.board-month-progress {
  margin-block: var(--space-1) var(--space-2);
}

.annual-progress progress {
  display: block;
  width: 100%;
  height: 6px;
  accent-color: var(--green);
}

.annual-card a {
  color: var(--ink);
  text-decoration: none;
}

.annual-card a:hover {
  color: var(--accent);
}
</style>

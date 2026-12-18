<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../../components/AppIcon.vue'
import TaskProgress from '../../components/TaskProgress.vue'
import { useCollection } from '../../collection/collection'
import ModulePage from '../../page/ModulePage.vue'
import { annualGoals, monthGoals, plan } from './collection'

// One year's goals and month goals. The year is in the address, so each year's plan can be linked to.
const route = useRoute()
const router = useRouter()
const goals = useCollection(annualGoals)
const stores = [goals, useCollection(monthGoals)]
const year = computed(() => plan.value?.year)
const done = computed(() => goals.rows.value.filter((goal) => goal.completed).length)

watch(() => route.query.year, (next, previous) => {
  if (route.name === 'annual-plan' && next !== previous) stores.forEach((store) => void store.load())
})
</script>

<template>
  <ModulePage :stores="stores">
    <div v-if="year" class="plan-year">
      <div class="plan-year-switch">
        <button class="icon-button" type="button" aria-label="上一年" data-tooltip="上一年" @click="router.push({ query: { year: year - 1 } })">
          <AppIcon name="chevronLeft" />
        </button>
        <h2>{{ year }} 年</h2>
        <button class="icon-button" type="button" aria-label="下一年" data-tooltip="下一年" @click="router.push({ query: { year: year + 1 } })">
          <AppIcon name="chevronRight" />
        </button>
      </div>
      <TaskProgress
        label="年度目标完成进度" :completed="done" :total="goals.rows.value.length" unit="项目标"
        empty="本年还没有年度目标。"
      />
    </div>
  </ModulePage>
</template>

<style scoped>
.plan-year {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-6);
  margin-top: var(--space-8);
}

.plan-year-switch {
  display: flex;
  align-items: center;
  gap: var(--space-1);
}

.plan-year h2 {
  min-width: 5em;
  font-size: var(--heading-size);
  font-weight: 600;
  text-align: center;
  font-variant-numeric: tabular-nums;
}

.plan-year .task-progress {
  flex: 1 1 16rem;
  max-width: 320px;
}
</style>

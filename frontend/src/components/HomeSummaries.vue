<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { readPlanning, readPractice } from '../planning'
import type { PlanningData, PracticeData } from '../planning'
import { readSettings, summaryModules } from '../settings'
import type { SummaryModule } from '../settings'
import { money, monthLabel, readWealthSummary, wealthMonthLink } from '../wealth'
import type { WealthSummary } from '../wealth'

const visible = ref<SummaryModule[]>([])
const planning = ref<PlanningData>()
const practice = ref<PracticeData>()
const wealth = ref<WealthSummary>()
const error = ref('')

const descriptions = computed(() => {
  const goals = planning.value
  const practiceData = practice.value
  const mostRecent = practiceData?.actions.reduce<(typeof practiceData.actions)[number] | undefined>((latest, action) => {
    if (!action.result) return latest
    if (!latest?.result || action.result.practicedOn > latest.result.practicedOn) return action
    return action.result.practicedOn === latest.result.practicedOn && action.id > latest.id ? action : latest
  }, undefined)
  return {
    dreams: goals?.dreams.length ? `已记录 ${goals.dreams.length} 项理想` : '记录一项人生理想',
    'annual-plan': goals?.annualGoals.length ? `本年 ${goals.annualGoals.length} 项目标` : '建立本年度的第一个目标',
    wealth: wealth.value?.month
      ? `${monthLabel(wealth.value.month)} · 净资产 ${money(wealth.value.netWorth)}`
      : '填写第一次月度盘点',
    practice: mostRecent?.result ? mostRecent.result.feedback || `${mostRecent.title} · ${mostRecent.result.minutes} 分钟` : '记录第一次练习',
  }
})

const cards = computed(() => summaryModules.flatMap((module) => {
  const name = module.name
  if (!visible.value.includes(name) || !(name in descriptions.value)) return []
  const description = descriptions.value[name as keyof typeof descriptions.value]
  const to = name === 'wealth' && wealth.value?.month ? wealthMonthLink(wealth.value.month) : { name }
  return [{ ...module, description, to }]
}))

async function loadSummaries() {
  error.value = ''
  try {
    const settings = await readSettings()
    visible.value = settings.homeSummaries
    await Promise.all([
      visible.value.some((name) => name === 'dreams' || name === 'annual-plan')
        ? readPlanning().then((data) => { planning.value = data }) : undefined,
      visible.value.includes('practice')
        ? readPractice().then((data) => { practice.value = data }) : undefined,
      visible.value.includes('wealth')
        ? readWealthSummary().then((data) => { wealth.value = data }) : undefined,
    ])
  } catch (cause) {
    error.value = (cause as Error).message
  }
}

onMounted(loadSummaries)
</script>

<template>
  <section v-if="cards.length || error" class="home-summaries" aria-label="模块摘要">
    <h2>模块摘要</h2>
    <p v-if="error" class="planning-meta">{{ error }}</p>
    <div class="summary-grid">
      <RouterLink v-for="card in cards" :key="card.name" :to="card.to" class="panel summary-card">
        <h3>{{ card.label }}</h3>
        <p>{{ card.description }}</p>
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.home-summaries {
  margin-top: 25px;
}

.home-summaries h2 {
  margin-bottom: 12px;
  font-size: 19px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
  gap: 12px;
}

.summary-card {
  display: block;
  color: var(--green);
  padding: 16px;
  text-decoration: none;
}

.summary-card:hover {
  background: #f5faf4;
}

.summary-card h3 {
  margin: 0 0 8px;
  font-size: 15px;
}

.summary-card p {
  color: var(--muted);
  overflow-wrap: anywhere;
  font-size: 14px;
}
</style>

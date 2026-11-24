<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import { readCareer } from '../career'
import { healthKinds, healthValue, readHealth } from '../health'
import { readHobbies, readLearning, readMoments } from '../library'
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
const career = ref<Awaited<ReturnType<typeof readCareer>>>()
const health = ref<Awaited<ReturnType<typeof readHealth>>>()
const learning = ref<Awaited<ReturnType<typeof readLearning>>>()
const hobbies = ref<Awaited<ReturnType<typeof readHobbies>>>()
const moments = ref<Awaited<ReturnType<typeof readMoments>>>()
const error = ref('')

const summaries = computed<Record<SummaryModule, { description: string; to?: RouteLocationRaw }>>(() => {
  const goals = planning.value
  const month = goals?.today.slice(0, 7)
  const monthGoals = goals?.monthGoals.filter((goal) => goal.month === month) ?? []
  const monthActions = goals?.actions.filter((action) => action.date.slice(0, 7) === month) ?? []
  const practiceData = practice.value
  const mostRecent = practiceData?.actions.reduce<(typeof practiceData.actions)[number] | undefined>((latest, action) => {
    if (!action.result) return latest
    if (!latest?.result || action.result.practicedOn > latest.result.practicedOn) return action
    return action.result.practicedOn === latest.result.practicedOn && action.id > latest.id ? action : latest
  }, undefined)
  const activeProjects = career.value?.projects.filter((project) => project.status === 'active').length ?? 0
  const nextContact = career.value?.contacts.filter((contact) => contact.nextDate)
    .sort((first, second) => first.nextDate!.localeCompare(second.nextDate!))[0]
  const lastHealth = health.value?.records[0]
  const studying = learning.value?.resources.filter((resource) => resource.status === 'active') ?? []
  const lastHobby = hobbies.value?.entries[0]
  const lastMoment = moments.value?.moments[0]
  return {
    dreams: { description: goals?.dreams.length ? `已记录 ${goals.dreams.length} 项理想` : '记录一项人生理想' },
    'annual-plan': {
      description: monthGoals.length
        ? `本月 ${monthGoals.length} 项月目标 · 已完成 ${monthActions.filter((action) => action.completed).length}/${monthActions.length} 项行动`
        : goals?.annualGoals.length ? '为本月安排目标与行动' : '建立本年度的第一个目标',
      to: monthGoals.length ? { name: 'annual-plan', query: { year: goals?.year, month: monthGoals[0]?.id } } : undefined,
    },
    career: {
      description: nextContact ? `${activeProjects} 项进行中 · ${nextContact.nextDate} 跟进${nextContact.name}`
        : activeProjects ? `${activeProjects} 项项目进行中` : '新建项目或记录一位联系人',
      to: nextContact ? { name: 'career', query: { contact: nextContact.id } } : undefined,
    },
    health: {
      description: lastHealth ? `${lastHealth.date} · ${lastHealth.name || healthKinds[lastHealth.kind]} ${healthValue(lastHealth)}` : '记录第一条健康数据',
      to: lastHealth ? undefined : { name: 'health', query: { record: 'new' } },
    },
    wealth: {
      description: wealth.value?.month ? `${monthLabel(wealth.value.month)} · 净资产 ${money(wealth.value.netWorth)}` : '填写第一次月度盘点',
      to: wealth.value?.month ? wealthMonthLink(wealth.value.month) : undefined,
    },
    practice: {
      description: mostRecent?.result ? mostRecent.result.feedback || `${mostRecent.title} · ${mostRecent.result.minutes} 分钟` : '记录第一次练习',
      to: mostRecent ? { name: 'practice', query: { action: mostRecent.id } } : { name: 'practice', query: { record: 'new' } },
    },
    learning: {
      description: studying.length ? `${studying.length} 项资料在学`
        : learning.value?.directions.length ? `${learning.value.directions.length} 个学习方向` : '建立第一个学习方向',
      to: studying[0] ? { name: 'learning', query: { resource: studying[0].id } } : undefined,
    },
    hobbies: {
      description: lastHobby ? `${lastHobby.date} · ${lastHobby.name}` : '收藏作品或记录一次活动',
      to: lastHobby ? { name: 'hobbies', query: { hobby: lastHobby.hobbyId } } : undefined,
    },
    moments: {
      description: lastMoment ? `${lastMoment.date ?? `${lastMoment.year} 年`} · ${lastMoment.title}` : '记录一个值得回看的时刻',
      to: lastMoment ? { name: 'moments', query: { year: lastMoment.year } } : undefined,
    },
  }
})

const cards = computed(() => summaryModules.flatMap((module) => {
  const name = module.name
  if (!visible.value.includes(name)) return []
  const { description, to = { name } } = summaries.value[name]
  return [{ ...module, description, to }]
}))

async function loadSummaries() {
  error.value = ''
  try {
    const settings = await readSettings()
    visible.value = settings.homeSummaries
    const results = await Promise.allSettled([
      visible.value.some((name) => name === 'dreams' || name === 'annual-plan')
        ? readPlanning().then((data) => { planning.value = data }) : undefined,
      visible.value.includes('practice')
        ? readPractice().then((data) => { practice.value = data }) : undefined,
      visible.value.includes('wealth')
        ? readWealthSummary().then((data) => { wealth.value = data }) : undefined,
      visible.value.includes('career')
        ? readCareer().then((data) => { career.value = data }) : undefined,
      visible.value.includes('health')
        ? readHealth().then((data) => { health.value = data }) : undefined,
      visible.value.includes('learning')
        ? readLearning().then((data) => { learning.value = data }) : undefined,
      visible.value.includes('hobbies')
        ? readHobbies().then((data) => { hobbies.value = data }) : undefined,
      visible.value.includes('moments')
        ? readMoments().then((data) => { moments.value = data }) : undefined,
    ])
    const failed = results.find((result) => result.status === 'rejected')
    if (failed) error.value = (failed.reason as Error).message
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
  margin-top: 28px;
}

.home-summaries h2 {
  margin-bottom: var(--space-3);
  font-size: var(--heading-size);
  line-height: 1.35;
}

.home-summaries > .planning-meta {
  margin-bottom: var(--space-3);
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 165px), 1fr));
  gap: var(--space-3);
}

.summary-card {
  position: relative;
  display: grid;
  align-content: start;
  gap: 6px;
  padding: var(--space-4);
  border-radius: var(--radius-card);
  background-color: var(--surface-subtle);
  background-image: linear-gradient(145deg, rgb(255 255 255 / 65%), transparent 78%);
  box-shadow: var(--glass-highlight), var(--shadow-glass);
  color: var(--ink);
  text-decoration: none;
}

.summary-card::after {
  content: '';
  position: absolute;
  inset: 22px 17px auto auto;
  width: 6px;
  height: 6px;
  border-top: 1.5px solid currentColor;
  border-right: 1.5px solid currentColor;
  color: var(--green);
  transform: rotate(45deg);
}

.summary-card:hover,
.summary-card:focus-visible {
  border-color: var(--line-strong);
}

.summary-card:hover {
  background-color: var(--surface-hover);
}

.summary-card h3 {
  margin: 0;
  padding-inline-end: var(--space-4);
  font-size: var(--subheading-size);
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.summary-card p {
  color: var(--muted);
  overflow-wrap: anywhere;
  font-size: var(--text-small);
  line-height: 1.55;
}

@supports ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .summary-card {
    background-color: rgb(246 252 248 / 58%);
    -webkit-backdrop-filter: var(--frost);
    backdrop-filter: var(--frost);
  }

  .summary-card:hover {
    background-color: rgb(234 246 238 / 86%);
  }
}
</style>

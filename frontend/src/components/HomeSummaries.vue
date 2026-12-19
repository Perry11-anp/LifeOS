<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import AppIcon from './AppIcon.vue'
import { readCareer } from '../career'
import type { Contact } from '../career'
import { healthKinds, healthValue, readHealth } from '../health'
import type { HealthRecord } from '../health'
import { dashboardRecordKey } from '../home-source'
import { readHobbies, readLearning, readMoments, resourceKinds } from '../library'
import { monthGoalLink, readPlanning, readPractice } from '../planning'
import type { PlanningData, PracticeData } from '../planning'
import { readSettings, summaryModules } from '../settings'
import type { SummaryModule } from '../settings'
import { money, monthLabel, readWealthSummary, wealthMonthLink } from '../wealth'
import type { WealthSummary } from '../wealth'

interface ModuleSummary {
  description: string
  empty?: boolean
  to?: RouteLocationRaw
  action?: string
  caption?: string
  headline?: string
  progress?: { label: string; completed: number; total: number }
  metric?: { value: string; label: string }
  followUp?: { date: string; overdue: boolean }
}

const emit = defineEmits<{ availability: [available: boolean]; settled: [] }>()
const featuredNames = new Set<SummaryModule>(['annual-plan', 'career', 'learning'])
const visible = ref<SummaryModule[]>([])
const planning = ref<PlanningData>()
const practice = ref<PracticeData>()
const wealth = ref<WealthSummary>()
const career = ref<Awaited<ReturnType<typeof readCareer>>>()
const health = ref<Awaited<ReturnType<typeof readHealth>>>()
const learning = ref<Awaited<ReturnType<typeof readLearning>>>()
const hobbies = ref<Awaited<ReturnType<typeof readHobbies>>>()
const moments = ref<Awaited<ReturnType<typeof readMoments>>>()
const loading = ref(true)
const error = ref('')

const summaries = computed<Record<SummaryModule, ModuleSummary>>(() => {
  const goals = planning.value
  const month = goals?.today.slice(0, 7)
  const monthGoals = goals?.monthGoals.filter((goal) => goal.month === month) ?? []
  const monthActions = goals?.actions.filter((action) => action.date.slice(0, 7) === month) ?? []
  const completedGoals = goals?.annualGoals.filter((goal) => goal.completed).length ?? 0
  const totalGoals = goals?.annualGoals.length ?? 0
  const firstMonthGoal = monthGoals[0]
  const practiceData = practice.value
  const mostRecent = practiceData?.actions.reduce<(typeof practiceData.actions)[number] | undefined>((latest, action) => {
    if (!action.result) return latest
    if (!latest?.result || action.result.practicedOn > latest.result.practicedOn) return action
    return action.result.practicedOn === latest.result.practicedOn && action.id > latest.id ? action : latest
  }, undefined)
  const careerData = career.value
  const activeProjects = careerData?.projects.filter((project) => project.status === 'active').length ?? 0
  const followUps = careerData?.contacts
    .filter((contact): contact is Contact & { nextDate: string } => contact.nextDate !== null)
    .sort((first, second) => first.nextDate.localeCompare(second.nextDate) || first.id - second.id) ?? []
  const nextContact = followUps[0]
  const overdue = Boolean(nextContact && careerData && nextContact.nextDate < careerData.today)
  const lastHealth = health.value?.records[0]
  // The newest weight leads, as on the health page; otherwise the newest record of any kind.
  const featuredHealth = health.value?.records.find((record) => record.kind === 'weight') ?? lastHealth
  const resources = learning.value?.resources ?? []
  const studying = resources.filter((resource) => resource.status === 'active')
  const ongoingResource = studying[0]
  const learned = resources.filter((resource) => resource.status === 'completed').length
  const lastHobby = hobbies.value?.entries[0]
  const lastMoment = moments.value?.moments[0]

  return {
    dreams: goals ? {
      metric: { value: String(goals.dreams.length), label: '项理想' },
      description: goals.dreams.length ? goals.dreams[0].title : '记录一项人生理想',
      empty: !goals.dreams.length,
    } : { description: '记录一项人生理想' },
    'annual-plan': goals ? {
      caption: '本年目标',
      empty: !totalGoals,
      headline: totalGoals ? undefined : '还没有年度目标',
      description: firstMonthGoal
        ? `本月 ${monthGoals.length} 项月目标` +
          (monthActions.length ? ` · ${monthActions.filter((action) => action.completed).length}/${monthActions.length} 项行动已完成` : '')
        : totalGoals ? '本月还没有月目标' : '从今年想完成的事开始',
      progress: totalGoals ? { label: '年度目标完成进度', completed: completedGoals, total: totalGoals } : undefined,
      action: firstMonthGoal ? '查看本月目标' : totalGoals ? '查看本年目标' : '新建年度目标',
      to: firstMonthGoal ? {
        ...monthGoalLink(firstMonthGoal.id, goals.year), state: { [dashboardRecordKey]: true },
      }
        : { name: 'annual-plan', query: { year: goals.year, new: totalGoals ? undefined : 'goal' } },
    } : { description: '目标进度暂不可用' },
    career: careerData ? {
      caption: overdue ? '跟进已逾期' : '待跟进',
      empty: !nextContact && !activeProjects,
      headline: nextContact?.name ?? '暂无跟进安排',
      description: nextContact ? `${followUps.length} 项待跟进 · ${activeProjects} 个项目进行中`
        : activeProjects ? `${activeProjects} 个项目进行中` : '管理项目和联系人',
      followUp: nextContact ? { date: nextContact.nextDate, overdue } : undefined,
      action: nextContact ? '查看跟进' : '打开事业看板',
      to: nextContact
        ? {
          name: 'career', query: { contact: nextContact.id, action: nextContact.actionId ?? undefined },
          state: { [dashboardRecordKey]: true },
        }
        : undefined,
    } : { description: '跟进安排暂不可用' },
    health: {
      caption: featuredHealth
        ? featuredHealth.kind === 'weight' ? '当前体重' : featuredHealth.name || `最近${healthKinds[featuredHealth.kind]}`
        : undefined,
      metric: featuredHealth ? healthMetric(featuredHealth) : undefined,
      description: featuredHealth ? `记录于 ${featuredHealth.date}` : '记录第一条健康数据',
      to: lastHealth ? undefined : { name: 'health', query: { record: 'new' } },
      empty: !lastHealth,
    },
    wealth: {
      caption: wealth.value?.month ? '净资产' : undefined,
      metric: wealth.value?.month ? { value: money(wealth.value.netWorth), label: '' } : undefined,
      description: wealth.value?.month ? `${monthLabel(wealth.value.month)}盘点` : '填写第一次月度盘点',
      to: wealth.value?.month ? wealthMonthLink(wealth.value.month) : undefined,
      empty: !wealth.value?.month,
    },
    practice: {
      description: mostRecent?.result ? mostRecent.result.feedback || `${mostRecent.title} · ${mostRecent.result.minutes} 分钟` : '记录第一次练习',
      to: mostRecent ? { name: 'practice', query: { action: mostRecent.id } } : { name: 'practice', query: { record: 'new' } },
      empty: !mostRecent,
    },
    learning: learning.value ? {
      caption: ongoingResource ? `在学 · ${resourceKinds[ongoingResource.kind]}` : '学习进度',
      empty: !resources.length && !learning.value.directions.length,
      headline: ongoingResource?.name ?? '暂无在学资料',
      description: resources.length ? `在学 ${studying.length} 项 · 已学完 ${learned}/${resources.length} 项`
        : learning.value.directions.length ? `${learning.value.directions.length} 个学习方向` : '建立第一个学习方向',
      progress: resources.length ? { label: '学习资料完成进度', completed: learned, total: resources.length } : undefined,
      action: ongoingResource ? '继续学习' : '打开学习看板',
      to: ongoingResource ? {
        name: 'learning', query: { resource: ongoingResource.id }, state: { [dashboardRecordKey]: true },
      } : undefined,
    } : { description: '学习进度暂不可用' },
    hobbies: {
      description: lastHobby ? `${lastHobby.date} · ${lastHobby.name}` : '收藏作品或记录一次活动',
      to: lastHobby ? { name: 'hobbies', query: { hobby: lastHobby.hobbyId } } : undefined,
      empty: !lastHobby,
    },
    moments: {
      description: lastMoment ? `${lastMoment.date ?? `${lastMoment.year} 年`} · ${lastMoment.title}` : '记录一个值得回看的时刻',
      to: lastMoment ? { name: 'moments', query: { year: lastMoment.year } } : undefined,
      empty: !lastMoment,
    },
  }
})

function healthMetric(record: HealthRecord) {
  const [value, label] = healthValue(record).split(' ')
  return { value, label }
}

// Cards with data come first and get the room; modules without data shrink to compact entries.
// Spans fill each row of the 12-column grid: the annual plan takes half a row, other cards a quarter,
// and a row that would be left short shares the free columns among its cards.
function rowSpans(wide: boolean[]) {
  const spans: number[] = []
  let row: boolean[] = []
  const close = () => {
    const wideCount = row.filter(Boolean).length
    const narrowCount = row.length - wideCount
    const narrow = narrowCount ? (12 - wideCount * 6) / narrowCount : 0
    spans.push(...row.map((isWide) => isWide ? (narrowCount ? 6 : 12 / wideCount) : narrow))
    row = []
  }
  for (const isWide of wide) {
    const used = row.reduce((sum, item) => sum + (item ? 6 : 3), 0)
    if (used + (isWide ? 6 : 3) > 12) close()
    row.push(isWide)
  }
  if (row.length) close()
  return spans
}

const cards = computed(() => {
  const all = summaryModules.flatMap((module) => {
    const name = module.name
    if (!visible.value.includes(name)) return []
    const { to = { name }, action = '打开板块', empty = false, ...summary } = summaries.value[name]
    return [{ ...module, ...summary, to, action, empty, featured: featuredNames.has(name) }]
  })
  const filled = all.filter((card) => !card.empty)
  const spans = rowSpans(filled.map((card) => card.name === 'annual-plan'))
  const compact = all.filter((card) => card.empty)
  const lastRow = compact.length % 3 || 3
  return [
    ...filled.map((card, index) => ({ ...card, span: spans[index] })),
    ...compact.map((card, index) => ({ ...card, span: index < compact.length - lastRow ? 4 : 12 / lastRow })),
  ]
})
const available = computed(() => !loading.value && (cards.value.length > 0 || Boolean(error.value)))
watch(available, (value) => emit('availability', value), { immediate: true })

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
  } finally {
    loading.value = false
    emit('settled')
  }
}

onMounted(loadSummaries)
</script>

<template>
  <section
    v-if="loading || available" id="home-module-summary" class="home-summaries"
    aria-label="模块摘要" tabindex="-1"
  >
    <h2>板块入口</h2>
    <p v-if="loading" class="loading" role="status">正在读取板块摘要…</p>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <div v-if="!loading" class="bento-grid">
      <RouterLink
        v-for="card in cards" :key="card.name" :to="card.to" class="summary-card"
        :class="[`span-${card.name}`, { 'is-featured': card.featured, 'is-empty': card.empty }]"
        :style="{ '--span': card.span }" :data-module="card.name"
      >
        <template v-if="card.empty">
          <AppIcon :name="card.icon" class="summary-icon" />
          <span class="summary-compact-copy">
            <h3>{{ card.label }}</h3>
            <span class="summary-description">{{ card.description }}</span>
          </span>
          <AppIcon name="chevronRight" class="summary-compact-arrow" />
        </template>
        <template v-else>
        <div class="summary-head">
          <AppIcon :name="card.icon" class="summary-icon" />
          <h3>{{ card.label }}</h3>
        </div>
        <div class="summary-body">
          <div class="summary-copy">
            <p v-if="card.caption" class="summary-caption">{{ card.caption }}</p>
            <p v-if="card.metric" class="summary-metric">
              <strong>{{ card.metric.value }}<span>{{ card.metric.label }}</span></strong>
            </p>
            <p v-else-if="card.name === 'annual-plan' && card.progress" class="summary-metric">
              <strong>{{ card.progress.completed }}<span> / {{ card.progress.total }}</span></strong>
              <span>项目标已完成</span>
            </p>
            <p v-else-if="card.headline" class="summary-headline">{{ card.headline }}</p>
            <p class="summary-description">{{ card.description }}</p>
          </div>
          <time v-if="card.followUp" :datetime="card.followUp.date" class="follow-up-date" :class="{ overdue: card.followUp.overdue }">
            <span class="sr-only">{{ card.followUp.date }}</span>
            <span aria-hidden="true">{{ Number(card.followUp.date.slice(5, 7)) }} 月</span>
            <strong aria-hidden="true">{{ card.followUp.date.slice(8, 10) }}</strong>
          </time>
        </div>
        <progress
          v-if="card.progress" class="summary-progress"
          :aria-label="card.progress.label" :value="card.progress.completed" :max="card.progress.total"
        />
        <span class="summary-action">{{ card.action }} <AppIcon name="chevronRight" /></span>
        </template>
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.home-summaries {
  container-type: inline-size;
  margin-top: var(--space-8);
  scroll-margin-top: 80px;
}

.home-summaries h2 {
  margin-bottom: var(--space-4);
  font-size: var(--heading-size);
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.3;
}

.home-summaries > .error-message {
  margin-bottom: var(--space-3);
}

.bento-grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  align-items: stretch;
  gap: var(--space-4);
}

.summary-card {
  display: flex;
  flex-direction: column;
  grid-column: span var(--span, 3);
  gap: var(--space-4);
  min-width: 0;
  min-height: 176px;
  padding: var(--space-5);
  border: 0;
  border-radius: var(--radius-2xl);
  background-color: var(--surface);
  box-shadow: var(--glass-rim), var(--shadow-glass);
  color: var(--ink);
  text-decoration: none;
  -webkit-tap-highlight-color: transparent;
  transition:
    box-shadow var(--duration) var(--ease),
    transform var(--duration) var(--ease-spring);
}

.summary-card.span-annual-plan:not(.is-empty) {
  min-height: 220px;
  padding: var(--space-6);
}

.summary-card.is-empty {
  flex-direction: row;
  align-items: center;
  gap: var(--space-3);
  min-height: 0;
  padding: var(--space-4) var(--space-5);
  border-radius: var(--radius-xl);
}

.summary-compact-copy {
  display: grid;
  flex: 1;
  gap: 2px;
  min-width: 0;
}

.summary-compact-copy h3 {
  font-size: var(--text-small);
  font-weight: 600;
  line-height: 1.4;
}

.summary-compact-copy .summary-description {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.summary-compact-arrow {
  flex: none;
  width: 20px;
  height: 20px;
  color: var(--faint);
  transition: transform var(--duration-fast) var(--ease), color var(--duration-fast) var(--ease);
}

.summary-card.is-empty:hover .summary-compact-arrow,
.summary-card.is-empty:focus-visible .summary-compact-arrow {
  color: var(--ink);
  transform: translateX(2px);
}

.summary-card:hover,
.summary-card:focus-visible {
  box-shadow: var(--glass-rim), 0 2px 4px rgb(24 24 28 / 6%), 0 24px 48px -24px rgb(24 24 28 / 32%);
  transform: translateY(-2px);
}

.summary-card:active {
  transform: scale(0.985);
}

.summary-head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-width: 0;
}

.summary-icon {
  color: var(--accent-ink);
}

.summary-head h3 {
  margin: 0;
  overflow: hidden;
  font-size: var(--text-small);
  font-weight: 600;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.summary-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: start;
  gap: var(--space-2);
  flex: 1;
}

.summary-copy {
  display: grid;
  align-content: start;
  gap: var(--space-1);
  min-width: 0;
  overflow-wrap: anywhere;
}

.summary-caption,
.summary-description {
  color: var(--muted);
  font-size: var(--text-caption);
  line-height: 1.45;
}

.summary-caption {
  color: var(--faint);
}

.summary-headline {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  font-size: 18px;
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.3;
}

.summary-metric {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  column-gap: var(--space-2);
  color: var(--muted);
  font-size: var(--text-caption);
}

.summary-metric strong {
  color: var(--ink);
  font-size: 36px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.04em;
  line-height: 1.05;
}

.summary-metric strong span {
  margin-left: var(--space-1);
  color: var(--faint);
  font-size: var(--subheading-size);
  font-weight: 500;
}

.span-annual-plan .summary-metric strong {
  font-size: 48px;
}

.summary-progress {
  width: 100%;
}

.follow-up-date {
  display: grid;
  justify-items: center;
  gap: 2px;
  min-width: 48px;
  padding: var(--space-2);
  border-radius: var(--radius-md);
  color: var(--ink);
  background: var(--surface-selected);
  font-size: 12px;
  line-height: 1.2;
}

.follow-up-date strong {
  font-size: 20px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
}

.follow-up-date.overdue {
  color: var(--error);
  background: var(--error-surface);
}

.summary-action {
  display: inline-flex;
  align-self: flex-start;
  align-items: center;
  gap: 2px;
  min-height: 32px;
  padding-inline: var(--space-3) var(--space-2);
  border-radius: var(--radius-pill);
  background: var(--surface-selected);
  color: var(--ink-soft);
  font-size: var(--text-caption);
  font-weight: 500;
  transition: background-color var(--duration-fast) var(--ease), color var(--duration-fast) var(--ease);
}

.summary-action .app-icon {
  width: 20px;
  height: 20px;
  color: var(--faint);
  transition: transform var(--duration-fast) var(--ease), color var(--duration-fast) var(--ease);
}

.summary-card:hover .summary-action,
.summary-card:focus-visible .summary-action {
  background: var(--tint-sheen), var(--accent);
  color: #fff;
}

.summary-card:hover .summary-action .app-icon,
.summary-card:focus-visible .summary-action .app-icon {
  color: #fff;
  transform: translateX(2px);
}

@supports ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .summary-card {
    background-color: var(--card-glass);
    -webkit-backdrop-filter: var(--frost);
    backdrop-filter: var(--frost);
  }

  .summary-card:hover {
    background-color: var(--card-glass-hover);
  }
}

@container (max-width: 900px) {
  .bento-grid {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }

  .summary-card {
    grid-column: span 3;
  }
}

@container (max-width: 560px) {
  .bento-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .summary-card {
    grid-column: 1;
    min-height: 0;
  }
}
</style>

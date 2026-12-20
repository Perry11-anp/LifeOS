<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import AppIcon from './AppIcon.vue'
import type { Read } from '../api'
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
  const hobbyName = hobbies.value?.hobbies.find((hobby) => hobby.id === lastHobby?.hobbyId)?.name
  const lastMoment = moments.value?.moments[0]

  return {
    dreams: goals ? {
      metric: { value: String(goals.dreams.length), label: '项理想' },
      headline: goals.dreams.length ? undefined : '暂无人生理想',
      description: goals.dreams.length ? goals.dreams[0].title : '记录一项人生理想',
      empty: !goals.dreams.length,
    } : { description: '记录一项人生理想' },
    'annual-plan': goals ? {
      caption: '本年目标',
      empty: !totalGoals,
      headline: totalGoals ? undefined : '暂无年度目标',
      description: firstMonthGoal
        ? `本月 ${monthGoals.length} 项月目标` +
          (monthActions.length ? ` · ${monthActions.filter((action) => action.completed).length}/${monthActions.length} 项行动已完成` : '')
        : totalGoals ? '本月还没有月目标' : '从今年想完成的事开始',
      progress: totalGoals ? { label: '年度目标完成进度', completed: completedGoals, total: totalGoals } : undefined,
      action: firstMonthGoal ? '查看本月目标' : undefined,
      to: firstMonthGoal ? {
        ...monthGoalLink(firstMonthGoal.id, goals.year), state: { [dashboardRecordKey]: true },
      }
        : { name: 'annual-plan', query: { year: goals.year, new: totalGoals ? undefined : 'goal' } },
    } : { description: '目标进度暂不可用' },
    career: careerData ? {
      caption: overdue ? '跟进已逾期' : '待跟进',
      empty: !nextContact && !activeProjects,
      headline: nextContact?.name ?? (activeProjects ? '暂无跟进安排' : '暂无项目和联系人'),
      description: nextContact ? `${followUps.length} 项待跟进 · ${activeProjects} 个项目进行中`
        : activeProjects ? `${activeProjects} 个项目进行中` : '管理项目和联系人',
      followUp: nextContact ? { date: nextContact.nextDate, overdue } : undefined,
      action: nextContact ? '查看跟进' : undefined,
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
      headline: featuredHealth ? undefined : '暂无健康数据',
      description: featuredHealth ? `记录于 ${featuredHealth.date}` : '记录第一条健康数据',
      to: lastHealth ? undefined : { name: 'health', query: { record: 'new' } },
      empty: !lastHealth,
    },
    wealth: {
      caption: wealth.value?.month ? '净资产' : undefined,
      metric: wealth.value?.month ? { value: money(wealth.value.netWorth), label: '' } : undefined,
      headline: wealth.value?.month ? undefined : '暂无月度盘点',
      description: wealth.value?.month ? `${monthLabel(wealth.value.month)}盘点` : '填写第一次月度盘点',
      to: wealth.value?.month ? wealthMonthLink(wealth.value.month) : undefined,
      empty: !wealth.value?.month,
    },
    practice: {
      caption: mostRecent ? '最近练习' : undefined,
      headline: mostRecent?.title ?? '暂无练习记录',
      description: mostRecent?.result
        ? [`${mostRecent.result.minutes} 分钟`, mostRecent.result.feedback].filter(Boolean).join(' · ')
        : '记录第一次练习',
      to: mostRecent ? { name: 'practice', query: { action: mostRecent.id } } : { name: 'practice', query: { record: 'new' } },
      empty: !mostRecent,
    },
    learning: learning.value ? {
      caption: ongoingResource ? `在学 · ${resourceKinds[ongoingResource.kind]}` : '学习进度',
      empty: !resources.length && !learning.value.directions.length,
      headline: ongoingResource?.name ?? (learning.value.directions.length ? '暂无在学资料' : '暂无学习方向'),
      description: resources.length ? `在学 ${studying.length} 项 · 已学完 ${learned}/${resources.length} 项`
        : learning.value.directions.length ? `${learning.value.directions.length} 个学习方向` : '建立第一个学习方向',
      progress: resources.length ? { label: '学习资料完成进度', completed: learned, total: resources.length } : undefined,
      action: ongoingResource ? '继续学习' : undefined,
      to: ongoingResource ? {
        name: 'learning', query: { resource: ongoingResource.id }, state: { [dashboardRecordKey]: true },
      } : undefined,
    } : { description: '学习进度暂不可用' },
    hobbies: {
      caption: lastHobby ? (lastHobby.kind === 'work' ? '最近作品' : '最近活动') : undefined,
      headline: lastHobby?.name ?? '暂无作品或活动',
      description: lastHobby ? [lastHobby.date, hobbyName].filter(Boolean).join(' · ') : '收藏作品或记录一次活动',
      to: lastHobby ? { name: 'hobbies', query: { hobby: lastHobby.hobbyId } } : undefined,
      empty: !lastHobby,
    },
    moments: {
      caption: lastMoment ? '最近时刻' : undefined,
      headline: lastMoment?.title ?? '暂无重要时刻',
      description: lastMoment
        ? [lastMoment.date ?? `${lastMoment.year} 年`, lastMoment.significance].filter(Boolean).join(' · ')
        : '记录一个值得回看的时刻',
      to: lastMoment ? { name: 'moments', query: { year: lastMoment.year } } : undefined,
      empty: !lastMoment,
    },
  }
})

function healthMetric(record: HealthRecord) {
  const [value, label] = healthValue(record).split(' ')
  return { value, label }
}

// Every module keeps its sidebar position and the same tile size, so the grid stays even as data arrives.
const cards = computed(() => summaryModules.flatMap((module) => {
  const name = module.name
  if (!visible.value.includes(name)) return []
  const { to = { name }, empty = false, ...summary } = summaries.value[name]
  return [{ ...module, ...summary, to, empty }]
}))
const available = computed(() => !loading.value && (cards.value.length > 0 || Boolean(error.value)))
watch(available, (value) => emit('availability', value), { immediate: true })

// Shows the module's earlier data at once, then the latest. Resolves to the error message of a failed read,
// so a hidden module's failure is never reported.
function settle<T>(read: Read<T>, show: (data: T) => void) {
  if (read.last !== undefined) show(read.last)
  return read.then(show).then(() => '', (cause: Error) => cause.message)
}

async function loadSummaries() {
  error.value = ''
  const settings = readSettings()
  // The settings only choose which cards show, so every module is read at the same time as them.
  const planningRead = settle(readPlanning(), (data) => { planning.value = data })
  const reads: Record<SummaryModule, Promise<string>> = {
    dreams: planningRead,
    'annual-plan': planningRead,
    career: settle(readCareer(), (data) => { career.value = data }),
    health: settle(readHealth(), (data) => { health.value = data }),
    wealth: settle(readWealthSummary(), (data) => { wealth.value = data }),
    practice: settle(readPractice(), (data) => { practice.value = data }),
    learning: settle(readLearning(), (data) => { learning.value = data }),
    hobbies: settle(readHobbies(), (data) => { hobbies.value = data }),
    moments: settle(readMoments(), (data) => { moments.value = data }),
  }
  // Reopening the home page shows the boards as they were at once.
  if (settings.last) {
    visible.value = settings.last.homeSummaries
    loading.value = false
    emit('settled')
  }
  try {
    visible.value = (await settings).homeSummaries
    const failures = await Promise.all(visible.value.map((name) => reads[name]))
    error.value = failures.find(Boolean) ?? ''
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
    <div v-if="!loading" class="summary-grid">
      <RouterLink
        v-for="card in cards" :key="card.name" :to="card.to" class="summary-card"
        :class="{ 'is-empty': card.empty }" :data-module="card.name"
      >
        <div class="summary-head">
          <AppIcon :name="card.icon" class="summary-icon" />
          <h3>{{ card.label }}</h3>
          <span class="summary-go"><span v-if="card.action" class="summary-go-label">{{ card.action }}</span><AppIcon name="chevronRight" /></span>
        </div>
        <div v-if="card.empty" class="summary-copy">
          <p class="summary-headline summary-missing">{{ card.headline }}</p>
          <p class="summary-start"><AppIcon name="plus" />{{ card.description }}</p>
        </div>
        <div v-else class="summary-body">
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
            <p v-if="card.description" class="summary-description">{{ card.description }}</p>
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
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.home-summaries {
  container: summaries / inline-size;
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

/* One tile size for every module: three columns, two on narrow screens, one only where two would cramp. */
.summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
}

.summary-card {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: var(--space-4);
  min-width: 0;
  min-height: 148px;
  padding: var(--space-5);
  border-radius: var(--radius-card);
  background-color: var(--surface);
  box-shadow: var(--glass-rim), var(--shadow-glass);
  color: var(--ink);
  text-decoration: none;
  -webkit-tap-highlight-color: transparent;
  transition:
    box-shadow var(--duration) var(--ease),
    transform var(--duration) var(--ease-spring);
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
  flex-shrink: 0;
  color: var(--accent-ink);
}

.summary-head h3 {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  font-size: var(--text-small);
  font-weight: 600;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Where the tile leads: a named destination when it goes deeper than the module page, otherwise just the chevron. */
.summary-go {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  gap: 2px;
  margin-inline-end: calc(var(--space-1) * -1);
  color: var(--faint);
  font-size: var(--text-caption);
  font-weight: 500;
  transition: color var(--duration-fast) var(--ease);
}

.summary-go .app-icon {
  width: 18px;
  height: 18px;
  transition: transform var(--duration-fast) var(--ease);
}

.summary-card:hover .summary-go,
.summary-card:focus-visible .summary-go {
  color: var(--ink);
}

.summary-card:hover .summary-go .app-icon,
.summary-card:focus-visible .summary-go .app-icon {
  transform: translateX(2px);
}

.summary-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: var(--space-3);
}

.summary-copy {
  display: grid;
  gap: 2px;
  min-width: 0;
  overflow-wrap: anywhere;
}

.summary-copy p {
  text-wrap: pretty;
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

.summary-description,
.summary-headline {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.summary-missing {
  color: var(--faint);
}

.summary-headline {
  font-size: 17px;
  font-weight: 650;
  letter-spacing: -0.01em;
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

/* The figure scales with the tile, so long amounts still fit a phone's two-column grid. */
.summary-metric strong {
  color: var(--ink);
  font-size: clamp(18px, 12cqi, 32px);
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.03em;
  line-height: 1.15;
}

.summary-metric strong span {
  margin-inline-start: var(--space-1);
  color: var(--faint);
  font-size: var(--text-small);
  font-weight: 500;
  letter-spacing: 0;
}

.summary-progress {
  width: 100%;
}

.follow-up-date {
  display: grid;
  justify-items: center;
  gap: 2px;
  min-width: 44px;
  padding: var(--space-1) var(--space-2);
  border-radius: var(--radius-md);
  color: var(--ink);
  background: var(--surface-selected);
  font-size: 12px;
  line-height: 1.2;
}

.follow-up-date strong {
  font-size: 18px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
}

.follow-up-date.overdue {
  color: var(--error);
  background: var(--error-surface);
}

/* A module with nothing recorded yet offers its first step instead of a figure. */
.summary-start {
  display: flex;
  margin-top: 2px;
  align-items: flex-start;
  gap: var(--space-1);
  color: var(--accent-ink);
  font-size: var(--text-caption);
  font-weight: 500;
  line-height: 1.45;
}

.summary-start .app-icon {
  flex-shrink: 0;
  width: 16px;
  height: 16px;
  margin-top: 1px;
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

@container summaries (max-width: 700px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--space-3);
  }
}

@container summaries (max-width: 560px) {
  .summary-card {
    gap: var(--space-3);
    min-height: 128px;
    padding: var(--space-4);
  }

  .summary-headline {
    font-size: 15px;
  }
}

/* Each tile is its own container: a narrow tile keeps the chevron and drops the destination's name. */
@container (max-width: 240px) {
  .summary-go-label {
    display: none;
  }
}

@container summaries (max-width: 300px) {
  .summary-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .summary-card {
    min-height: 0;
  }
}
</style>

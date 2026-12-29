<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import type { Read } from '@/api'
import { Icon } from '@/components/ui/icon'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { readCareer } from '@/career'
import type { Contact } from '@/career'
import { healthValue, readHealth } from '@/health'
import { dashboardRecordKey } from '@/home-source'
import { t } from '@/i18n'
import { formatDate, formatMinutes, formatMonth, shortMonthName } from '@/i18n/format'
import { readJournalSummary } from '@/journal'
import { readHobbies, readLearning, readMoments } from '@/library'
import { monthGoalLink, readPlanning, readPractice } from '@/planning'
import type { PlanningData, PracticeData } from '@/planning'
import { pageIcon } from '@/navigation'
import { useQuickCreateLinks } from '@/quick-create'
import { readSettings, summaryModules } from '@/settings'
import type { SummaryModule } from '@/settings'
import { money, readWealthSummary, wealthMonthLink } from '@/wealth'
import type { WealthSummary } from '@/wealth'

interface ModuleSummary {
  description: string
  empty?: boolean
  to?: RouteLocationRaw
  action?: string
  caption?: string
  headline?: string
  progress?: { label: string; completed: number; total: number }
  metric?: { value: string; label?: string }
  followUp?: { date: string; overdue: boolean }
}

const emit = defineEmits<{ settled: [] }>()
const createLink = useQuickCreateLinks()
const visible = ref<SummaryModule[]>([])
const journal = ref<Awaited<ReturnType<typeof readJournalSummary>>>()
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
    // Whether it is written, and never what: others may see this page.
    journal: !journal.value ? { description: t('summary.journal.unavailable') } : journal.value.written ? {
      headline: t('summary.journal.written'),
      description: t('summary.journal.month', { n: journal.value.monthCount }),
    } : { headline: t('summary.journal.none'), description: t('summary.journal.start'), empty: true, to: createLink('journal') },
    dreams: goals ? {
      metric: { value: String(goals.dreams.length), label: t('summary.dreams.count') },
      headline: goals.dreams.length ? undefined : t('summary.dreams.none'),
      description: goals.dreams.length ? goals.dreams[0].title : t('summary.dreams.start'),
      empty: !goals.dreams.length,
    } : { description: t('summary.dreams.start') },
    'annual-plan': goals ? {
      caption: t('summary.plan.caption'),
      empty: !totalGoals,
      headline: totalGoals ? undefined : t('summary.plan.none'),
      description: firstMonthGoal
        ? [
          t('summary.plan.month', { n: monthGoals.length }),
          monthActions.length && t('summary.plan.monthActions', {
            completed: monthActions.filter((action) => action.completed).length, total: monthActions.length,
          }),
        ].filter(Boolean).join(' · ')
        : t(totalGoals ? 'summary.plan.noMonth' : 'summary.plan.start'),
      progress: totalGoals ? { label: t('summary.plan.progress'), completed: completedGoals, total: totalGoals } : undefined,
      action: firstMonthGoal ? t('summary.plan.open') : undefined,
      to: firstMonthGoal ? {
        ...monthGoalLink(firstMonthGoal.id, goals.year), state: { [dashboardRecordKey]: true },
      }
        : { name: 'annual-plan', query: { year: goals.year, new: totalGoals ? undefined : 'goal' } },
    } : { description: t('summary.plan.unavailable') },
    career: careerData ? {
      caption: t(overdue ? 'summary.career.overdue' : 'summary.career.next'),
      empty: !nextContact && !activeProjects,
      headline: nextContact?.name ?? t(activeProjects ? 'summary.career.noFollowUp' : 'summary.career.none'),
      description: [
        nextContact && t('summary.career.followUps', { n: followUps.length }),
        activeProjects && t('summary.career.active', { n: activeProjects }),
      ].filter(Boolean).join(' · ') || t('summary.career.start'),
      followUp: nextContact ? { date: nextContact.nextDate, overdue } : undefined,
      action: nextContact ? t('summary.career.open') : undefined,
      to: nextContact
        ? {
          name: 'career', query: { contact: nextContact.id, action: nextContact.actionId ?? undefined },
          state: { [dashboardRecordKey]: true },
        }
        : undefined,
    } : { description: t('summary.career.unavailable') },
    health: {
      caption: featuredHealth
        ? featuredHealth.kind === 'weight' ? t('summary.health.weight')
          : featuredHealth.name || t('summary.health.latest', { kind: t(`health.kind.${featuredHealth.kind}`) })
        : undefined,
      metric: featuredHealth ? healthValue(featuredHealth) : undefined,
      headline: featuredHealth ? undefined : t('summary.health.none'),
      description: featuredHealth ? t('summary.health.recorded', { date: formatDate(featuredHealth.date) }) : t('summary.health.start'),
      to: lastHealth ? undefined : { name: 'health', query: { record: 'new' } },
      empty: !lastHealth,
    },
    wealth: {
      caption: wealth.value?.month ? t('summary.wealth.caption') : undefined,
      metric: wealth.value?.month ? { value: money(wealth.value.netWorth) } : undefined,
      headline: wealth.value?.month ? undefined : t('summary.wealth.none'),
      description: wealth.value?.month ? t('summary.wealth.month', { month: formatMonth(wealth.value.month) }) : t('summary.wealth.start'),
      to: wealth.value?.month ? wealthMonthLink(wealth.value.month) : undefined,
      empty: !wealth.value?.month,
    },
    practice: {
      caption: mostRecent ? t('summary.practice.caption') : undefined,
      headline: mostRecent?.title ?? t('summary.practice.none'),
      description: mostRecent?.result
        ? [formatMinutes(mostRecent.result.minutes), mostRecent.result.feedback].filter(Boolean).join(' · ')
        : t('summary.practice.start'),
      to: mostRecent ? { name: 'practice', query: { action: mostRecent.id } } : { name: 'practice', query: { record: 'new' } },
      empty: !mostRecent,
    },
    learning: learning.value ? {
      caption: ongoingResource ? t('summary.learning.active', { kind: t(`learning.kind.${ongoingResource.kind}`) }) : t('summary.learning.caption'),
      empty: !resources.length && !learning.value.directions.length,
      headline: ongoingResource?.name ?? t(learning.value.directions.length ? 'summary.learning.noActive' : 'summary.learning.none'),
      description: resources.length ? t('summary.learning.count', { active: studying.length, learned, total: resources.length })
        : learning.value.directions.length ? t('summary.learning.directions', { n: learning.value.directions.length }) : t('summary.learning.start'),
      progress: resources.length ? { label: t('summary.learning.progress'), completed: learned, total: resources.length } : undefined,
      action: ongoingResource ? t('summary.learning.open') : undefined,
      to: ongoingResource ? {
        name: 'learning', query: { resource: ongoingResource.id }, state: { [dashboardRecordKey]: true },
      } : undefined,
    } : { description: t('summary.learning.unavailable') },
    hobbies: {
      caption: lastHobby ? t(`summary.hobbies.${lastHobby.kind}`) : undefined,
      headline: lastHobby?.name ?? t('summary.hobbies.none'),
      description: lastHobby ? [formatDate(lastHobby.date), hobbyName].filter(Boolean).join(' · ') : t('summary.hobbies.start'),
      to: lastHobby ? { name: 'hobbies', query: { hobby: lastHobby.hobbyId } } : undefined,
      empty: !lastHobby,
    },
    moments: {
      caption: lastMoment ? t('summary.moments.caption') : undefined,
      headline: lastMoment?.title ?? t('summary.moments.none'),
      description: lastMoment
        ? [lastMoment.date ? formatDate(lastMoment.date) : lastMoment.year, lastMoment.significance].filter(Boolean).join(' · ')
        : t('summary.moments.start'),
      to: lastMoment ? { name: 'moments', query: { year: lastMoment.year } } : undefined,
      empty: !lastMoment,
    },
  }
})

// Every module keeps its sidebar position and the same tile size, so the grid stays even as data arrives.
const cards = computed(() => summaryModules.flatMap((name) => {
  if (!visible.value.includes(name)) return []
  const { to = { name }, empty = false, ...summary } = summaries.value[name]
  return [{ name, ...summary, to, empty }]
}))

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
    journal: settle(readJournalSummary(), (data) => { journal.value = data }),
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
  <section v-if="loading || cards.length || error" class="@container grid gap-3" :aria-label="t('home.boards')">
    <h2 class="mt-2 text-heading">{{ t('home.boards') }}</h2>
    <p v-if="error" class="text-destructive" role="alert">{{ error }}</p>
    <!-- One tile size for every page: three columns, two on narrow screens, one only where two would cramp. -->
    <div class="grid gap-3 max-md:gap-2 @min-[330px]:grid-cols-2 @min-[720px]:grid-cols-3">
      <template v-if="loading"><Skeleton v-for="tile in 6" :key="tile" class="min-h-28 rounded-card" /></template>
      <RouterLink
        v-for="card in cards" v-else :key="card.name" :to="card.to" :data-module="card.name"
        class="group focus-ring flex min-h-28 min-w-0 flex-col justify-between gap-2 rounded-card bg-card p-(--card-padding) glass transition-[box-shadow,translate,scale] duration-(--duration) hover:-translate-y-0.5 hover:shadow-card active:scale-98"
      >
        <div class="flex min-w-0 items-center gap-1 text-caption">
          <Icon :name="pageIcon[card.name]" class="text-primary-ink" />
          <h3 class="min-w-0 flex-1 truncate">{{ t(`nav.${card.name}`) }}</h3>
          <span v-if="card.action" class="truncate text-muted-foreground max-md:hidden">{{ card.action }}</span>
          <Icon name="chevronRight" class="text-faint-foreground transition-[translate] group-hover:translate-x-0.5" />
        </div>
        <div v-if="card.empty" class="grid gap-1">
          <p class="font-medium text-muted-foreground">{{ card.headline }}</p>
          <p class="flex items-start gap-1 text-caption text-primary-ink"><Icon name="plus" />{{ card.description }}</p>
        </div>
        <div v-else class="flex items-end justify-between gap-2">
          <div class="grid min-w-0">
            <p v-if="card.caption" class="text-caption text-muted-foreground">{{ card.caption }}</p>
            <p v-if="card.metric" class="text-heading font-semibold tabular-nums wrap-anywhere">
              {{ card.metric.value }}<span v-if="card.metric.label" class="ml-1 text-caption font-normal tracking-normal text-muted-foreground">{{ card.metric.label }}</span>
            </p>
            <p v-else-if="card.name === 'annual-plan' && card.progress" class="text-heading font-semibold tabular-nums">
              {{ card.progress.completed }}<span class="ml-1 text-caption font-normal tracking-normal text-muted-foreground">/ {{ card.progress.total }} {{ t('summary.plan.completed') }}</span>
            </p>
            <p v-else-if="card.headline" class="line-clamp-2 font-semibold">{{ card.headline }}</p>
            <p v-if="card.description" class="line-clamp-2 text-caption text-muted-foreground">{{ card.description }}</p>
          </div>
          <time
            v-if="card.followUp" :datetime="card.followUp.date"
            class="grid shrink-0 justify-items-center rounded-control bg-accent p-1 text-micro max-md:hidden" :class="{ 'bg-destructive-soft text-destructive': card.followUp.overdue }"
          >{{ shortMonthName(card.followUp.date) }}<strong class="text-lead leading-3 tabular-nums">{{ Number(card.followUp.date.slice(8)) }}</strong></time>
        </div>
        <Progress v-if="card.progress" :label="card.progress.label" :value="card.progress.completed" :max="card.progress.total" />
      </RouterLink>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import AddButton from '../components/AddButton.vue'
import AppIcon from '../components/AppIcon.vue'
import DeleteRecordButton from '../components/DeleteRecordButton.vue'
import TaskProgress from '../components/TaskProgress.vue'
import { linkAnnualGoal, readPlanning, saveDream } from '../planning'
import type { Dream, PlanningData } from '../planning'

const route = useRoute()
const router = useRouter()
const data = ref<PlanningData>()
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const saveError = ref('')
const mode = ref<'view' | 'new' | 'edit'>('view')
const draft = ref({ title: '', reason: '', criteria: '', targetDate: '' })
const selected = computed(() => {
  const dreams = data.value?.dreams ?? []
  return dreams.find((dream) => dream.id === Number(route.query.dream)) ?? dreams[0]
})
const goalToLink = ref<number | null>(null)
const availableGoals = computed(() => data.value?.annualChoices.filter((goal) => goal.dreamId !== selected.value?.id) ?? [])
const goalsByDream = computed(() => {
  const groups = new Map<number, PlanningData['annualChoices']>()
  for (const goal of data.value?.annualChoices ?? []) {
    if (goal.dreamId === null) continue
    const goals = groups.get(goal.dreamId) ?? []
    goals.push(goal)
    groups.set(goal.dreamId, goals)
  }
  return groups
})
const linkedGoals = computed(() => goalsByDream.value.get(selected.value?.id ?? 0) ?? [])
const dreamColumns = computed(() => {
  const cards = (data.value?.dreams ?? []).map((dream) => {
    const goals = goalsByDream.value.get(dream.id) ?? []
    return { dream, total: goals.length, completed: goals.filter((goal) => goal.completed).length }
  })
  return [
    { name: '待关联年度目标', items: cards.filter((card) => !card.total) },
    { name: '已有年度目标', items: cards.filter((card) => card.total) },
  ]
})

function goalOption(goal: PlanningData['annualChoices'][number]) {
  const owner = data.value?.dreams.find((dream) => dream.id === goal.dreamId)
  return `${goal.year} 年 · ${goal.title}${owner ? `（当前关联 ${owner.title}）` : ''}`
}

async function updateGoalLink(goalId: number, dreamId: number | null) {
  if (!data.value || saving.value) return
  saving.value = true
  saveError.value = ''
  try {
    const { id, dreamId: savedDreamId, year, title, completed } = await linkAnnualGoal(goalId, dreamId)
    const index = data.value.annualChoices.findIndex((goal) => goal.id === id)
    if (index !== -1) data.value.annualChoices[index] = { id, dreamId: savedDreamId, year, title, completed }
    goalToLink.value = null
  } catch (error) {
    saveError.value = (error as Error).message
  } finally {
    saving.value = false
  }
}

function attachGoal() {
  if (selected.value && goalToLink.value !== null) void updateGoalLink(goalToLink.value, selected.value.id)
}

async function loadDreams() {
  const reading = readPlanning()
  // Reopening the page shows what it showed before at once; the latest replaces it when it arrives.
  const showLast = !data.value && reading.last !== undefined
  if (showLast) data.value = reading.last
  loading.value = !showLast
  loadError.value = ''
  try {
    data.value = await reading
  } catch (error) {
    loadError.value = (error as Error).message
  } finally {
    loading.value = false
  }
}

async function dreamDeleted() {
  await router.replace({ name: 'dreams' })
  await loadDreams()
}

function openForm(dream?: Dream) {
  draft.value = dream
    ? { title: dream.title, reason: dream.reason, criteria: dream.criteria, targetDate: dream.targetDate ?? '' }
    : { title: '', reason: '', criteria: '', targetDate: '' }
  saveError.value = ''
  mode.value = dream ? 'edit' : 'new'
}

async function submitDream() {
  if (saving.value || !draft.value.title.trim() || !data.value) return
  saving.value = true
  saveError.value = ''
  try {
    const saved = await saveDream(
      { ...draft.value, targetDate: draft.value.targetDate || null },
      mode.value === 'edit' ? selected.value?.id : undefined,
    )
    const index = data.value.dreams.findIndex((dream) => dream.id === saved.id)
    if (index === -1) data.value.dreams.push(saved)
    else data.value.dreams[index] = saved
    mode.value = 'view'
    await router.replace({ name: 'dreams', query: { dream: saved.id } })
  } catch (error) {
    saveError.value = (error as Error).message
  } finally {
    saving.value = false
  }
}

onMounted(loadDreams)
</script>

<template>
  <header class="page-header"><h1>人生理想</h1></header>
  <p v-if="loading" class="loading" role="status">正在读取人生理想…</p>
  <div v-else-if="loadError" class="load-error">
    <p class="error-message" role="alert">{{ loadError }}</p>
    <button type="button" class="secondary-button" @click="loadDreams">重新加载</button>
  </div>

  <div v-else-if="data" class="planning-view">
    <section class="panel planning-panel" aria-labelledby="dream-board-title">
      <div class="planning-header">
        <h2 id="dream-board-title">理想看板</h2>
        <AddButton label="新建理想" :disabled="saving" @click="openForm()" />
      </div>
      <p v-if="data.dreams.length === 0 && mode === 'view'" class="planning-empty">还没有理想。</p>
      <div v-if="data.dreams.length" class="record-board" aria-label="理想看板" role="group">
        <section v-for="column in dreamColumns" :key="column.name" class="record-board-column" :aria-label="column.name">
          <h3>{{ column.name }}</h3>
          <p v-if="!column.items.length" class="planning-meta">暂无理想</p>
          <ul v-else class="planning-menu">
            <li v-for="{ dream, completed, total } in column.items" :key="dream.id">
              <RouterLink
                :to="{ name: 'dreams', query: { dream: dream.id } }"
                :aria-current="dream.id === selected?.id ? 'true' : undefined"
                @click="mode = 'view'; goalToLink = null; saveError = ''"
              >
                {{ dream.title }}
                <time v-if="dream.targetDate" class="planning-meta" :datetime="dream.targetDate">{{ dream.targetDate }}</time>
              </RouterLink>
              <TaskProgress v-if="total" :label="dream.title + '的目标完成进度'"
                :completed="completed" :total="total" unit="项目标" />
            </li>
          </ul>
        </section>
      </div>
    </section>

    <section v-if="mode !== 'view'" class="panel planning-panel" aria-labelledby="dream-form-title">
      <h2 id="dream-form-title">{{ mode === 'edit' ? '编辑理想' : '新建理想' }}</h2>
      <form class="planning-form" @submit.prevent="submitDream">
        <label class="planning-wide">理想名称<input v-model="draft.title" maxlength="200" :readonly="saving" required /></label>
        <label>为什么重要<textarea v-model="draft.reason" rows="3" maxlength="2000" :readonly="saving"></textarea></label>
        <label>实现标准<textarea v-model="draft.criteria" rows="3" maxlength="2000" :readonly="saving"></textarea></label>
        <label>目标日期<input v-model="draft.targetDate" type="date" max="9999-12-31" :readonly="saving" /></label>
        <div class="planning-actions planning-wide">
          <button type="submit" class="primary-button" :disabled="saving || !draft.title.trim()">保存理想</button>
          <button type="button" class="secondary-button" :disabled="saving" @click="mode = 'view'">取消</button>
        </div>
        <p v-if="saveError" class="error-message planning-wide" role="alert">{{ saveError }}</p>
      </form>
    </section>

    <section v-else-if="selected" class="panel planning-panel" aria-label="理想详情">
      <div class="planning-header">
        <h2>{{ selected.title }}</h2>
        <div class="planning-actions">
          <button type="button" class="secondary-button" :disabled="saving" @click="openForm(selected)">编辑理想</button>
          <DeleteRecordButton :key="selected.id" resource="dreams" :id="selected.id" label="删除理想" :name="selected.title"
            :disabled="saving" details="关联的年度目标会保留，并解除与此理想的关联。" @deleted="dreamDeleted" />
        </div>
      </div>
      <dl v-if="selected.reason || selected.criteria || selected.targetDate" class="planning-facts">
        <template v-if="selected.reason"><dt>为什么重要</dt><dd>{{ selected.reason }}</dd></template>
        <template v-if="selected.criteria"><dt>实现标准</dt><dd>{{ selected.criteria }}</dd></template>
        <template v-if="selected.targetDate"><dt>目标日期</dt><dd><time :datetime="selected.targetDate">{{ selected.targetDate }}</time></dd></template>
      </dl>
      <div class="planning-subsection">
        <h3>关联年度目标</h3>
        <TaskProgress label="关联年度目标完成进度" :completed="linkedGoals.filter((goal) => goal.completed).length"
          :total="linkedGoals.length" unit="项目标" empty="还没有关联年度目标。" />
        <ul v-if="linkedGoals.length" class="planning-menu">
          <li v-for="goal in linkedGoals" :key="goal.id" class="dream-link-row">
            <RouterLink :to="{ name: 'annual-plan', query: { year: goal.year, goal: goal.id } }">
              {{ goal.title }} <span class="planning-meta">{{ goal.year }} 年 · {{ goal.completed ? '已完成' : '进行中' }}</span>
            </RouterLink>
            <button
              class="icon-button row-icon" type="button" :disabled="saving" :aria-label="'解除关联：' + goal.title"
              data-tooltip="解除关联" @click="updateGoalLink(goal.id, null)"
            ><AppIcon name="linkOff" /></button>
          </li>
        </ul>
        <form v-if="availableGoals.length" class="planning-form" @submit.prevent="attachGoal">
          <label>
            已有年度目标
            <select v-model="goalToLink" :disabled="saving" required>
              <option :value="null" disabled>选择要关联的目标</option>
              <option v-for="goal in availableGoals" :key="goal.id" :value="goal.id">
                {{ goalOption(goal) }}
              </option>
            </select>
          </label>
          <div class="planning-actions">
            <button type="submit" class="secondary-button" :disabled="saving || goalToLink === null">关联已有目标</button>
          </div>
        </form>
        <p v-if="saveError" class="error-message" role="alert">{{ saveError }}</p>
        <RouterLink class="link-action" :to="{ name: 'annual-plan', query: { dream: selected.id, new: 'goal' } }">
          <AppIcon name="plus" />为此理想新建年度目标<AppIcon name="chevronRight" />
        </RouterLink>
      </div>
    </section>
  </div>
</template>

<style scoped>
.dream-link-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.dream-link-row a {
  flex: 1;
}
</style>

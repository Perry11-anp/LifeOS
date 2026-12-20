<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import type { Action, PracticeResult } from '../api'
import AddButton from '../components/AddButton.vue'
import AppIcon from '../components/AppIcon.vue'
import TaskProgress from '../components/TaskProgress.vue'
import DeleteRecordButton from '../components/DeleteRecordButton.vue'
import RowActions from '../components/RowActions.vue'
import PracticeResultFields from '../components/PracticeResultFields.vue'
import PracticeResultForm from '../components/PracticeResultForm.vue'
import { practiceResultDraft, practiceResultFrom } from '../components/practice-form'
import {
  createPlannedAction,
  monthGoalLink,
  patchPlannedAction,
  readPlanning,
  readPractice,
  saveSkill,
} from '../planning'
import type { PlanningData, PracticeData, Skill } from '../planning'

type PracticeMode = 'schedule' | 'record' | 'edit'

const route = useRoute()
const router = useRouter()
const data = ref<PracticeData>()
const loadError = ref('')
const loading = ref(true)
const planning = ref<PlanningData>()
const planningLoading = ref(false)
const planningError = ref('')
let planningRequest = 0

const skillEditor = ref<'add' | 'rename'>()
const skillName = ref('')
const skillSaving = ref(false)
const skillError = ref('')

const editor = ref<PracticeMode>()
const editingAction = ref<Action>()
const resultActionId = ref<number>()
const resultSaving = ref(false)
const draft = ref({ title: '', date: '', skillId: 0, monthGoalId: null as number | null, difficulty: '', method: '' })
const resultDraft = ref(practiceResultDraft(''))
const editingYear = ref<number>()
const saving = ref(false)
const saveError = ref('')
const busy = computed(() => saving.value || resultSaving.value || skillSaving.value)

const feedbackNotice = ref('')

function positiveId(value: unknown) {
  if (typeof value !== 'string' || !/^[1-9]\d*$/.test(value)) return undefined
  const id = Number(value)
  return Number.isSafeInteger(id) ? id : undefined
}

const linkedActionId = computed(() => positiveId(route.query.action))
const linkedMonthId = computed(() => positiveId(route.query.month))
const linkedYear = computed(() => {
  const value = positiveId(route.query.year)
  return value && value >= 1900 && value <= 9999 ? value : undefined
})
const linkedAction = computed(() => data.value?.actions.find((action) => action.id === linkedActionId.value))
const selectedSkill = computed(() => {
  const skillId = linkedAction.value?.skillId ?? positiveId(route.query.skill)
  return data.value?.skills.find((skill) => skill.id === skillId) ?? data.value?.skills[0]
})
const selectedActions = computed(() => data.value?.actions.filter((action) => action.skillId === selectedSkill.value?.id) ?? [])
const scheduled = computed(() => selectedActions.value.filter((action) => !action.result)
  .sort((first, second) => first.date.localeCompare(second.date) || first.id - second.id))
const recorded = computed(() => selectedActions.value.filter((action) => action.result)
  .sort((first, second) => (second.result?.practicedOn ?? '').localeCompare(first.result?.practicedOn ?? '') || second.id - first.id))
const totalMinutes = computed(() => recorded.value.reduce((total, action) => total + (action.result?.minutes ?? 0), 0))
const lastFeedback = computed(() => recorded.value.find(({ result }) => result?.feedback || result?.nextStep)?.result)
const actionGroups = computed(() => [
  { name: '已安排练习', actions: scheduled.value, empty: '还没有待完成的练习。' },
  { name: '练习记录', actions: recorded.value, empty: '还没有练习记录。' },
])
const editorTitle = computed(() => ({ schedule: '安排练习', record: '记录练习', edit: '更正练习信息' })[editor.value ?? 'schedule'])
const editingDirectRecord = computed(() => editingAction.value?.scheduled === false)
const includedPlanningYear = computed(() =>
  editingYear.value ?? linkedYear.value ?? linkedAction.value?.annualYear ?? (data.value && Number(data.value.today.slice(0, 4))),
)
const linkedMonth = computed(() => planning.value?.monthGoals.find((month) => month.id === linkedMonthId.value))

async function loadPractice() {
  const reading = readPractice()
  // Reopening the page shows what it showed before at once; the latest replaces it when it arrives.
  const showLast = !data.value && reading.last !== undefined
  if (showLast) data.value = reading.last
  loading.value = !showLast
  loadError.value = ''
  try {
    data.value = await reading
  } catch (cause) {
    loadError.value = (cause as Error).message
  } finally {
    loading.value = false
  }
}

async function loadPlanning(year?: number) {
  if (year === undefined) return
  const requestId = ++planningRequest
  planningLoading.value = true
  planningError.value = ''
  const reading = readPlanning(year)
  planning.value ??= reading.last
  try {
    const result = await reading
    if (requestId === planningRequest) planning.value = result
  } catch (cause) {
    if (requestId === planningRequest) planningError.value = (cause as Error).message
  } finally {
    if (requestId === planningRequest) planningLoading.value = false
  }
}

watch(includedPlanningYear, loadPlanning, { immediate: true })
watch(() => route.query.month, () => {
  if (!saving.value) editingYear.value = undefined
})

function startSkillEditor(mode: 'add' | 'rename') {
  skillError.value = ''
  skillName.value = mode === 'rename' ? selectedSkill.value?.name ?? '' : ''
  skillEditor.value = mode
}

async function selectSkill(id: number) {
  const query = { ...route.query, skill: id, action: undefined }
  await router.replace({ name: 'practice', query })
}

async function submitSkill() {
  const name = skillName.value.trim()
  if (!data.value || busy.value || !name) return
  skillSaving.value = true
  skillError.value = ''
  try {
    const skill = await saveSkill({ name }, skillEditor.value === 'rename' ? selectedSkill.value?.id : undefined)
    replaceSkill(skill)
    if (skillEditor.value === 'add') await selectSkill(skill.id)
    skillEditor.value = undefined
  } catch (cause) {
    skillError.value = (cause as Error).message
  } finally {
    skillSaving.value = false
  }
}

function replaceSkill(skill: Skill) {
  const skills = data.value?.skills
  if (!skills) return
  const index = skills.findIndex((existing) => existing.id === skill.id)
  if (index === -1) skills.push(skill)
  else skills[index] = skill
}

async function removeSkill(id: number) {
  if (!data.value) return
  const removedActions = new Set(data.value.actions.filter((action) => action.skillId === id).map((action) => action.id))
  data.value.skills = data.value.skills.filter((skill) => skill.id !== id)
  data.value.actions = data.value.actions.filter((action) => action.skillId !== id)
  if (removedActions.has(resultActionId.value ?? 0)) resultActionId.value = undefined
  if (draft.value.skillId === id) closeEditor()
  skillEditor.value = undefined
  feedbackNotice.value = '已删除技能和相关练习。'
  await router.replace({ name: 'practice', query: { skill: selectedSkill.value?.id } })
}

function closeEditor() {
  editor.value = undefined
  editingAction.value = undefined
  saveError.value = ''
}

function openEditor(mode: PracticeMode, action?: Action) {
  if (!data.value || !selectedSkill.value || busy.value) return
  resultActionId.value = undefined
  saveError.value = ''
  feedbackNotice.value = ''
  editingAction.value = action
  editingYear.value = action?.annualYear ?? linkedYear.value ?? Number(data.value.today.slice(0, 4))
  draft.value = {
    date: action?.date ?? data.value.today,
    title: action?.title ?? '',
    skillId: action?.skillId ?? selectedSkill.value.id,
    monthGoalId: action ? action.monthGoalId ?? null : linkedMonth.value?.id ?? null,
    difficulty: action?.difficulty ?? '',
    method: action?.method ?? '',
  }
  resultDraft.value = practiceResultDraft(data.value.today)
  editor.value = mode
}

function changeGoalYear(event: Event) {
  const target = event.target as HTMLSelectElement
  editingYear.value = Number(target.value)
  draft.value.monthGoalId = null
}

function replaceAction(action: Action) {
  const actions = data.value?.actions
  if (!actions) return
  const index = actions.findIndex((existing) => existing.id === action.id)
  if (index === -1) actions.push(action)
  else actions[index] = action
}

async function removePractice(id: number) {
  if (!data.value) return
  data.value.actions = data.value.actions.filter((action) => action.id !== id)
  if (resultActionId.value === id) resultActionId.value = undefined
  if (editingAction.value?.id === id) closeEditor()
  feedbackNotice.value = '已删除练习。'
  if (linkedActionId.value === id) {
    await router.replace({ name: 'practice', query: { ...route.query, skill: selectedSkill.value?.id, action: undefined } })
  }
}

async function submitPractice() {
  const title = draft.value.title.trim()
  if (busy.value || !title || !editor.value) return
  saving.value = true
  saveError.value = ''
  try {
    const result = editor.value === 'record' ? practiceResultFrom(resultDraft.value) : undefined
    const payload = { ...draft.value, title, date: result?.practicedOn ?? draft.value.date }
    const action = editingAction.value
      ? await patchPlannedAction(editingAction.value.id, payload)
      : await createPlannedAction({ ...payload, kind: 'practice', result })
    replaceAction(action)
    feedbackNotice.value = modeNotice(editor.value)
    closeEditor()
    await router.replace({ name: 'practice', query: { ...route.query, skill: action.skillId, action: action.id } })
  } catch (cause) {
    saveError.value = (cause as Error).message
  } finally {
    saving.value = false
  }
}

function modeNotice(mode: PracticeMode) {
  if (mode === 'schedule') return '已安排练习。'
  if (mode === 'record') return '已记录练习。'
  return '已保存更正。'
}

function openResult(action: Action) {
  if (busy.value) return
  closeEditor()
  feedbackNotice.value = ''
  resultActionId.value = action.id
}

async function saveResult(action: Action, result: PracticeResult) {
  const updated = await patchPlannedAction(action.id, { result })
  replaceAction(updated)
  resultActionId.value = undefined
  feedbackNotice.value = '已保存练习结果。'
}

let initializedMonth: number | undefined
watch([linkedMonth, selectedSkill, linkedActionId, busy], ([month, skill, actionId, pending]) => {
  if (!month) return
  if (!skill || actionId || pending || editor.value || initializedMonth === month.id) return
  initializedMonth = month.id
  openEditor('schedule')
})

watch([linkedAction, selectedSkill], async ([action]) => {
  if (!action) return
  await nextTick()
  document.getElementById(`practice-action-${action.id}`)?.scrollIntoView({ block: 'nearest' })
}, { flush: 'post' })

watch([data, () => route.query.record, selectedSkill, busy], ([loaded, mode, skill, pending]) => {
  if (!loaded || mode !== 'new' || pending) return
  if (skill) {
    openEditor('record')
    void router.replace({ name: 'practice', query: { ...route.query, record: undefined } })
  } else if (!skillEditor.value) {
    startSkillEditor('add')
  }
})

onMounted(loadPractice)
</script>

<template>
  <header class="page-header">
    <h1>刻意练习</h1>
    <RouterLink
      v-if="linkedMonth && !linkedAction"
      class="link-action"
      :to="monthGoalLink(linkedMonth.id, planning?.year)"
    ><AppIcon name="arrowLeft" />返回月目标「{{ linkedMonth.title }}」</RouterLink>
  </header>

  <p v-if="loading" class="loading" role="status">正在读取练习…</p>
  <div v-else-if="loadError" class="load-error">
    <p class="error-message" role="alert">{{ loadError }}</p>
    <button type="button" class="secondary-button" @click="loadPractice">重新加载</button>
  </div>

  <template v-else-if="data">
    <section class="panel practice-panel" aria-label="技能">
      <div class="practice-heading">
        <h2>技能</h2>
        <AddButton label="新增技能" :disabled="busy" @click="startSkillEditor('add')" />
      </div>
      <div v-if="selectedSkill" class="selected-skill">
        <label>
          当前技能
          <select
            aria-label="当前技能"
            :value="selectedSkill.id"
            :disabled="busy"
            @change="(event) => selectSkill(Number((event.target as HTMLSelectElement).value))"
          >
            <option v-for="skill in data.skills" :key="skill.id" :value="skill.id">{{ skill.name }}</option>
          </select>
        </label>
        <button type="button" class="secondary-button" :disabled="busy" @click="startSkillEditor('rename')">更正技能名称</button>
        <DeleteRecordButton
          :key="selectedSkill.id"
          resource="skills"
          :id="selectedSkill.id"
          label="删除技能"
          :name="selectedSkill.name"
          details="这个技能的全部练习安排和结果也会删除，相关每日计划会同步移除这些练习。"
          :disabled="busy"
          @deleted="removeSkill(selectedSkill.id)"
        />
      </div>
      <p v-else class="practice-muted">先新增一项想练习的技能。</p>

      <form v-if="skillEditor" class="skill-form" aria-label="编辑技能" @submit.prevent="submitSkill">
        <label>
          技能名称
          <input v-model="skillName" type="text" maxlength="200" required :readonly="skillSaving" />
        </label>
        <div class="practice-buttons">
          <button type="submit" class="primary-button" :disabled="busy || !skillName.trim()">保存技能</button>
          <button type="button" class="secondary-button" :disabled="skillSaving" @click="skillEditor = undefined">取消</button>
        </div>
        <p v-if="skillError" class="error-message" role="alert">{{ skillError }}</p>
      </form>
    </section>

    <template v-if="selectedSkill">
      <section class="panel practice-panel" aria-label="练习概况">
        <div class="practice-heading">
          <div>
            <h2>{{ selectedSkill.name }} · 练习概况</h2>
            <p class="practice-muted">{{ recorded.length }} 次练习 · 累计 {{ totalMinutes }} 分钟</p>
          </div>
          <div class="practice-buttons">
            <button type="button" class="secondary-button" :disabled="busy" @click="openEditor('schedule')">
              <AppIcon name="calendar" />安排练习
            </button>
            <button type="button" class="primary-button" :disabled="busy" @click="openEditor('record')">
              <AppIcon name="plus" />记录练习
            </button>
          </div>
        </div>
        <TaskProgress
          label="练习完成进度" :completed="recorded.length" :total="selectedActions.length" unit="次"
          empty="该技能还没有安排或记录练习。"
        />
        <dl v-if="lastFeedback && (lastFeedback.feedback || lastFeedback.nextStep)" class="last-feedback">
          <template v-if="lastFeedback.feedback">
            <dt>上次反馈</dt>
            <dd>{{ lastFeedback.feedback }}</dd>
          </template>
          <template v-if="lastFeedback.nextStep">
            <dt>下次改进点</dt>
            <dd>{{ lastFeedback.nextStep }}</dd>
          </template>
        </dl>
        <p v-if="feedbackNotice" class="practice-notice" role="status">{{ feedbackNotice }}</p>
      </section>

      <section v-if="editor" class="panel practice-panel" aria-label="编辑练习">
        <h2>{{ editorTitle }}</h2>
        <form @submit.prevent="submitPractice">
          <fieldset :disabled="busy" class="practice-fields">
            <label>
              练习名称
              <input v-model="draft.title" type="text" maxlength="200" required />
            </label>
            <label>
              练习技能
              <select v-model="draft.skillId" aria-label="练习技能" required>
                <option v-for="skill in data.skills" :key="skill.id" :value="skill.id">{{ skill.name }}</option>
              </select>
            </label>
            <label v-if="editor !== 'record' && !editingDirectRecord">
              执行日期
              <input v-model="draft.date" type="date" required />
            </label>
            <label>
              练习难点
              <input v-model="draft.difficulty" type="text" maxlength="200" />
            </label>
            <label class="wide-field">
              练习方法
              <textarea v-model="draft.method" rows="3" maxlength="2000"></textarea>
            </label>
            <label v-if="planning && planning.years.length > 1">
              关联目标年份
              <select :value="includedPlanningYear" aria-label="关联目标年份" @change="changeGoalYear">
                <option v-for="year in planning.years" :key="year" :value="year">{{ year }} 年</option>
              </select>
            </label>
            <label>
              关联月目标（可选）
              <select v-model="draft.monthGoalId" aria-label="关联月目标（可选）" :disabled="planningLoading || !!planningError">
                <option :value="null">无关联</option>
                <option v-for="month in planning?.monthGoals" :key="month.id" :value="month.id">{{ month.month }} · {{ month.title }}</option>
              </select>
            </label>
            <div v-if="planningError" class="wide-field">
              <p class="error-message" role="alert">{{ planningError }}</p>
              <button type="button" class="secondary-button" @click="loadPlanning(includedPlanningYear)">重新加载月目标</button>
            </div>
            <PracticeResultFields v-if="editor === 'record'" v-model="resultDraft" class="wide-field" />
            <p v-if="saveError" class="error-message wide-field" role="alert">{{ saveError }}</p>
            <div class="practice-buttons wide-field">
              <button type="submit" class="primary-button" :disabled="!draft.title.trim()">{{ saving ? '正在保存…' : '保存练习' }}</button>
              <button type="button" class="secondary-button" @click="closeEditor">取消</button>
            </div>
          </fieldset>
        </form>
      </section>

      <div class="record-board practice-board" aria-label="练习看板" role="group">
        <section v-for="group in actionGroups" :key="group.name" class="record-board-column" :aria-label="group.name">
          <h2>{{ group.name }}</h2>
          <p v-if="!group.actions.length" class="practice-muted">{{ group.empty }}</p>
          <ul v-else class="practice-list">
            <li
              v-for="action in group.actions"
              :id="`practice-action-${action.id}`"
              :key="action.id"
              class="practice-record hover-row"
              :class="{ highlighted: action.id === linkedActionId }"
            >
              <div class="practice-heading">
                <div>
                  <h3>{{ action.title }}</h3>
                  <p class="practice-muted">
                    <time :datetime="action.result?.practicedOn ?? action.date">{{ action.result?.practicedOn ?? action.date }}</time>
                    <template v-if="action.result"> · {{ action.result.minutes }} 分钟</template>
                  </p>
                </div>
                <RowActions label="练习操作">
                  <button
                    v-if="action.result" type="button" class="icon-button" aria-label="更正练习结果" data-tooltip="更正练习结果"
                    :disabled="busy" @click="openResult(action)"
                  ><AppIcon name="clipboard" /></button>
                  <button
                    type="button" class="icon-button" aria-label="更正练习信息" data-tooltip="更正练习信息"
                    :disabled="busy" @click="openEditor('edit', action)"
                  ><AppIcon name="edit" /></button>
                  <DeleteRecordButton
                    resource="actions"
                    :id="action.id"
                    label="删除练习"
                    :name="action.title"
                    :details="action.result ? '练习结果也会删除，相关每日计划和月目标进度会同步更新。' : '相关每日计划和月目标进度会同步更新。'"
                    :disabled="busy"
                    @deleted="removePractice(action.id)"
                  />
                  <template #main>
                    <button v-if="!action.result" type="button" class="primary-button" :disabled="busy" @click="openResult(action)">完成练习</button>
                  </template>
                </RowActions>
              </div>
              <dl v-if="action.difficulty || action.method || action.result?.feedback || action.result?.nextStep" class="record-details">
                <template v-if="action.difficulty"><dt>难点</dt><dd>{{ action.difficulty }}</dd></template>
                <template v-if="action.method"><dt>方法</dt><dd>{{ action.method }}</dd></template>
                <template v-if="action.result?.feedback"><dt>反馈</dt><dd>{{ action.result.feedback }}</dd></template>
                <template v-if="action.result?.nextStep"><dt>下次改进点</dt><dd>{{ action.result.nextStep }}</dd></template>
              </dl>
              <RouterLink
                v-if="action.monthGoalId"
                class="link-action"
                :to="monthGoalLink(action.monthGoalId, action.annualYear, action.scheduled === false ? undefined : action.id)"
              >查看月目标<AppIcon name="chevronRight" /></RouterLink>
              <PracticeResultForm
                v-if="resultActionId === action.id"
                :date="data.today"
                :result="action.result"
                :save="(result) => saveResult(action, result)"
                :disabled="saving || skillSaving"
                @cancel="resultActionId = undefined"
                @pending-change="resultSaving = $event"
              />
            </li>
          </ul>
        </section>
      </div>
    </template>
  </template>
</template>

<style scoped>
.practice-board {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 295px), 1fr));
}

.practice-panel {
  padding: var(--panel-padding);
}

.practice-panel + .practice-panel {
  margin-top: var(--space-6);
}

.practice-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3) var(--space-4);
}

.practice-heading > div:first-child {
  min-width: 0;
}

h2 {
  font-size: var(--heading-size);
  font-weight: 600;
  overflow-wrap: anywhere;
}

h3 {
  margin: 0;
  font-size: var(--subheading-size);
  overflow-wrap: anywhere;
}

.practice-muted, .practice-notice {
  margin-top: var(--space-1);
  color: var(--muted);
  font-size: var(--text-caption);
  line-height: 1.5;
  font-variant-numeric: tabular-nums;
}

.practice-notice {
  margin-top: var(--space-3);
  color: var(--accent-ink);
}

.selected-skill, .skill-form {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-top: var(--space-4);
}

.selected-skill > label, .skill-form > label {
  flex: 0 1 280px;
}

.skill-form > .error-message {
  flex-basis: 100%;
}

.practice-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.practice-fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  min-width: 0;
  gap: var(--space-4);
  margin: var(--space-4) 0 0;
  padding: 0;
  border: 0;
}

.wide-field {
  grid-column: 1 / -1;
}

label {
  display: grid;
  align-content: start;
  min-width: 0;
  gap: var(--space-2);
  color: var(--muted);
  font-size: var(--text-caption);
  font-weight: 500;
}

input, select, textarea {
  min-width: 0;
  min-height: 40px;
  width: 100%;
  padding: 8px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-field);
  background-color: var(--field-surface);
  color: var(--ink);
  font: inherit;
  font-size: var(--text-small);
  font-weight: 400;
}

select {
  padding-right: 36px;
}

textarea {
  resize: vertical;
}

.last-feedback, .record-details {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  gap: var(--space-2) var(--space-4);
  margin: var(--space-4) 0 0;
  font-size: var(--text-small);
  line-height: 1.5;
}

dt {
  color: var(--faint);
  font-size: var(--text-caption);
  font-weight: 500;
}

dd {
  margin: 0;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.practice-list {
  display: grid;
  gap: var(--space-1);
  margin-top: var(--space-2);
  padding: 0;
  list-style: none;
}

.practice-record {
  min-width: 0;
  padding: var(--space-3) 0;
  border-bottom: 1px solid var(--line);
  scroll-margin-block: var(--space-5);
}

.practice-record:last-child {
  border-bottom: 0;
}

.highlighted {
  border-radius: var(--radius-sm);
  padding-inline: var(--space-3);
  background: var(--accent-soft);
}

@media (max-width: 520px) {
  .practice-fields {
    grid-template-columns: 1fr;
  }
}
</style>

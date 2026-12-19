<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { actionLinkOptions, request } from '../../api'
import type { Action, PracticeResult } from '../../api'
import AppIcon from '../../components/AppIcon.vue'
import PracticeResultFields from '../../components/PracticeResultFields.vue'
import PracticeResultForm from '../../components/PracticeResultForm.vue'
import { practiceResultDraft, practiceResultFrom } from '../../components/practice-form'
import type { CollectionStore, Row } from '../../collection/collection'
import FieldValue from '../../collection/FieldValue.vue'
import { monthGoalLink, saveRecord } from '../../planning'
import AppMenu from '../../ui/AppMenu.vue'
import { confirmDanger } from '../../ui/confirm'
import { useChange } from '../../ui/focus'
import { practice, sessionsOf } from './collection'

// A skill's sessions: planned ahead or recorded once done, completed with their result, corrected or deleted.
// Coming from a month goal (`?month=`) or the home page's shortcut (`?record=new`) fills in the form.
type Mode = 'schedule' | 'record' | 'edit' | 'result'
const props = defineProps<{ store: CollectionStore; row: Row }>()
const route = useRoute()
const field = props.store.collection.fields.find((item) => item.key === 'sessions')!
const editing = ref<{ mode: Mode; action?: Action }>()
const shown = computed(() => [...editing.value && !editing.value.action ? [undefined] : [], ...sessionsOf(props.row.id)])
const draft = ref({ title: '', date: '', difficulty: '', method: '', monthGoalId: null as number | null })
const result = ref(practiceResultDraft(''))
const months = ref<{ id: number; label: string }[]>([])
const { busy, error, run } = useChange(() => props.store.load())

function open(mode: Mode, action?: Action) {
  const today = practice.value?.today ?? ''
  draft.value = {
    title: action?.title ?? '', date: action?.date ?? today, difficulty: action?.difficulty ?? '', method: action?.method ?? '',
    monthGoalId: action ? action.monthGoalId ?? null : Number(route.query.month) || null,
  }
  result.value = practiceResultDraft(today)
  editing.value = { mode, action }
  if (mode !== 'result' && !months.value.length) {
    actionLinkOptions().then((options) => { months.value = options.sources.plan }, (cause: Error) => { error.value = cause.message })
  }
}

function submit({ mode, action }: NonNullable<typeof editing.value>) {
  void run(async () => {
    const done = mode === 'record' ? practiceResultFrom(result.value) : undefined
    const values = { ...draft.value, date: done?.practicedOn ?? draft.value.date }
    await saveRecord('/api/actions', action ? values : { ...values, kind: 'practice', skillId: props.row.id, result: done }, action?.id)
    editing.value = undefined
  })
}

async function complete(action: Action, done: PracticeResult) {
  await saveRecord('/api/actions', { result: done }, action.id)
  editing.value = undefined
  await props.store.load()
}

const details = (action: Action) => [
  ['难点', action.difficulty], ['方法', action.method], ['反馈', action.result?.feedback], ['下次改进点', action.result?.nextStep],
].filter(([, text]) => text)

const menu = (action: Action) => [
  ...action.result ? [{ label: '更正练习结果', run: () => open('result', action) }] : [],
  { label: '更正练习信息', run: () => open('edit', action) },
  {
    label: '删除练习', danger: true,
    run: () => void run(() => confirmDanger({
      title: `删除「${action.title}」？`, action: '删除练习',
      details: [`${action.result ? '练习结果也会删除，' : ''}相关每日计划和月目标进度会同步更新。`],
      run: () => request(`/api/actions/${action.id}`, '删除失败，请重试。', { method: 'DELETE' }, true),
    })),
  },
]

onMounted(() => { if (route.query.record === 'new') open('record') })
</script>

<template>
  <div class="property-editor">
    <FieldValue :field="field" :row="row" />
    <div v-if="!editing" class="property-tools">
      <button type="button" class="ghost-button" @click="open('schedule')"><AppIcon name="calendar" />安排练习</button>
      <button type="button" class="ghost-button" @click="open('record')"><AppIcon name="plus" />记录练习</button>
    </div>
    <ul v-if="shown.length" class="property-list">
      <li v-for="action in shown" :key="action?.id ?? 'new'">
        <template v-if="editing && editing.action?.id === action?.id">
          <PracticeResultForm
            v-if="editing.mode === 'result'" :date="practice?.today ?? ''" :result="action?.result"
            :save="(done) => complete(action!, done)" @cancel="editing = undefined"
          />
          <form v-else class="planning-form" aria-label="练习" @submit.prevent="submit(editing)">
            <label>练习名称<input v-model="draft.title" maxlength="200" required /></label>
            <label v-if="editing.mode !== 'record' && action?.scheduled !== false">执行日期<input v-model="draft.date" type="date" required /></label>
            <label>练习难点<input v-model="draft.difficulty" maxlength="200" /></label>
            <label>关联月目标（可选）
              <select v-model="draft.monthGoalId" aria-label="关联月目标（可选）">
                <option :value="null">无关联</option>
                <option v-for="month in months" :key="month.id" :value="month.id">{{ month.label }}</option>
              </select>
            </label>
            <label class="planning-wide">练习方法<textarea v-model="draft.method" rows="3" maxlength="2000"></textarea></label>
            <PracticeResultFields v-if="editing.mode === 'record'" v-model="result" class="planning-wide" />
            <div class="planning-actions planning-wide">
              <button class="primary-button" type="submit" :disabled="busy || !draft.title.trim()">保存练习</button>
              <button class="secondary-button" type="button" @click="editing = undefined">取消</button>
            </div>
          </form>
        </template>
        <template v-else-if="action">
          <span class="property-item">
            <span>{{ action.title }}</span>
            <span class="property-meta">
              <time :datetime="action.result?.practicedOn ?? action.date">{{ action.result?.practicedOn ?? action.date }}</time>
              · {{ action.result ? `${action.result.minutes} 分钟` : '待练习' }}
            </span>
            <span v-for="[label, text] in details(action)" :key="label" class="property-meta session-detail">{{ label }}：{{ text }}</span>
            <RouterLink v-if="action.monthGoalId" class="property-meta" :to="monthGoalLink(action.monthGoalId, action.annualYear)">
              查看月目标
            </RouterLink>
          </span>
          <button v-if="!action.result" type="button" class="ghost-button" :disabled="busy" @click="open('result', action)">完成练习</button>
          <span class="row-menu"><AppMenu :label="`「${action.title}」的更多操作`" :items="menu(action)" /></span>
        </template>
      </li>
    </ul>
    <p v-else class="property-meta">还没有安排或记录练习。</p>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.session-detail {
  white-space: pre-wrap;
}
</style>

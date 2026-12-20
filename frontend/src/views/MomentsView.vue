<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import AddButton from '../components/AddButton.vue'
import AppIcon from '../components/AppIcon.vue'
import DeleteRecordButton from '../components/DeleteRecordButton.vue'
import RowActions from '../components/RowActions.vue'
import { readMoments, saveMoment, useLibraryRecords } from '../library'
import type { Moment } from '../library'
import { useQuickCreate } from '../quick-create'

const route = useRoute()
const router = useRouter()
const { data, loadingError, error, saving, load, submit } = useLibraryRecords(readMoments)
const selectedYear = ref<number | ''>('')
const form = ref<{ id?: number; title: string; year: number; date: string; significance: string; goalId: number | null }>()
const momentComposer = useTemplateRef<HTMLFormElement>('moment-composer')
const originalGoalId = computed(() => data.value?.moments.find((record) => record.id === form.value?.id)?.goalId)
const goalChoices = computed(() => data.value?.goals.filter((goal) => goal.completed || goal.id === originalGoalId.value) ?? [])
const linkedMoment = computed(() => data.value?.moments.find((record) => String(record.id) === route.query.moment))
const years = computed(() => [...new Set(data.value?.moments.map(({ year }) => year) ?? [])])
const timeline = computed(() => years.value.filter((year) => !selectedYear.value || selectedYear.value === year))
watch([years, () => route.query.year], ([available, query]) => {
  if (typeof query === 'string' && available.includes(Number(query))) selectedYear.value = Number(query)
}, { immediate: true })
watch(linkedMoment, async (record) => {
  if (!record) return
  selectedYear.value = record.year
  await nextTick()
  document.getElementById(`moment-${record.id}`)?.focus()
}, { immediate: true })

function openMoment(record?: Moment) {
  const goal = data.value?.goals.find((item) => String(item.id) === route.query.goal && item.completed)
  form.value = {
    id: record?.id, title: record?.title ?? goal?.title ?? '',
    year: record?.year ?? Number(data.value?.today.slice(0, 4)), date: record?.date ?? '',
    significance: record?.significance ?? '', goalId: record ? record.goalId : goal?.id ?? null,
  }
  error.value = ''
}

watch([data, () => route.query.goal], ([loaded, goal]) => {
  if (loaded && goal && !form.value) openMoment()
})
useQuickCreate('moments', () => Boolean(data.value && !loadingError.value && !saving.value), () => openMoment(), momentComposer)

async function closeForm() {
  form.value = undefined
  if (route.query.goal) await router.replace({ name: 'moments' })
}

async function momentDeleted(id: number) {
  if (form.value?.id === id) form.value = undefined
  if (String(id) === route.query.moment) await router.replace({ name: 'moments' })
  await load()
  if (selectedYear.value && !years.value.includes(selectedYear.value)) selectedYear.value = ''
}

function submitMoment() {
  const entry = form.value
  if (!entry) return
  void submit(async () => {
    const { id, date, goalId, ...values } = entry
    const saved = await saveMoment({
      ...values, date: date || null, goalId: id && goalId === originalGoalId.value ? undefined : goalId,
    }, id)
    if (selectedYear.value) selectedYear.value = saved.year
    await closeForm()
  })
}
</script>

<template>
  <header class="page-header"><h1>重要时刻</h1></header>
  <div v-if="loadingError" class="load-error">
    <p class="error-message" role="alert">{{ loadingError }}</p>
    <button class="secondary-button" type="button" @click="load">重新加载</button>
  </div>
  <p v-else-if="!data" class="loading" role="status">正在读取重要时刻…</p>
  <div v-if="data" class="planning-view">
    <section class="panel planning-panel" aria-labelledby="timeline-heading">
      <div class="planning-header">
        <h2 id="timeline-heading">成长时间线</h2>
        <AddButton label="记录重要时刻" @click="openMoment()" />
      </div>
      <form
        v-if="form" ref="moment-composer" class="planning-form planning-subsection"
        :aria-label="form.id ? '更正重要时刻' : '记录重要时刻'"
        tabindex="-1" @submit.prevent="submitMoment"
      >
        <label class="planning-wide">时刻名称<input v-model="form.title" maxlength="200" required /></label>
        <label>发生年份<input v-model.number="form.year" type="number" min="1" max="9999" required /></label>
        <label>具体日期（可空）
          <input v-model="form.date" type="date" @change="form.date && (form.year = Number(form.date.slice(0, 4)))" />
        </label>
        <label class="planning-wide">意义<textarea v-model="form.significance" rows="4" maxlength="8000" /></label>
        <label class="planning-wide">
          关联年度目标
          <select v-model="form.goalId" :disabled="saving">
            <option :value="null">不关联年度目标</option>
            <option v-for="goal in goalChoices" :key="goal.id" :value="goal.id">
              {{ goal.year }} 年 · {{ goal.title }}{{ goal.completed ? '' : '（已关联，目标已重新打开）' }}
            </option>
          </select>
        </label>
        <div class="planning-actions planning-wide">
          <button class="primary-button" type="submit" :disabled="saving">保存时刻</button>
          <button class="secondary-button" type="button" @click="closeForm">取消</button>
        </div>
      </form>
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      <label v-if="years.length" class="planning-controls year-select">筛选年份
        <select v-model="selectedYear">
          <option value="">全部年份</option>
          <option v-for="year in years" :key="year" :value="year">{{ year }} 年</option>
        </select>
      </label>
      <p v-else-if="!form" class="planning-empty">暂无重要时刻。</p>
      <div v-if="timeline.length" class="record-board" aria-label="重要时刻看板" role="group">
        <section v-for="year in timeline" :key="year" class="record-board-column" :aria-label="`${year} 年`">
          <h3>{{ year }} 年</h3>
          <ul class="planning-action-list timeline">
            <li
              v-for="record in data.moments.filter((item) => item.year === year)" :id="`moment-${record.id}`"
              :key="record.id" class="hover-row" :aria-current="record.id === linkedMoment?.id ? 'true' : undefined" tabindex="-1"
            >
              <div class="planning-header">
                <h4>{{ record.title }}</h4>
                <RowActions label="重要时刻操作">
                  <button
                    class="icon-button" type="button" aria-label="更正时刻" data-tooltip="更正时刻" @click="openMoment(record)"
                  ><AppIcon name="edit" /></button>
                  <DeleteRecordButton
                    resource="moments" :id="record.id" label="删除重要时刻" :name="record.title" :disabled="saving"
                    @deleted="momentDeleted(record.id)"
                  />
                </RowActions>
              </div>
              <p class="planning-meta">{{ record.date ?? `只记得 ${year} 年` }}</p>
              <p v-if="record.significance" class="significance">{{ record.significance }}</p>
              <RouterLink
                v-for="goal in data.goals.filter((item) => item.id === record.goalId)" :key="goal.id"
                class="link-action" :to="{ name: 'annual-plan', query: { year: goal.year, goal: goal.id } }"
              >查看年度目标 · {{ goal.title }}<AppIcon name="chevronRight" /></RouterLink>
            </li>
          </ul>
        </section>
      </div>
    </section>
  </div>
</template>

<style scoped>
.year-select select {
  min-height: 40px;
  padding: 8px 36px 8px 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-control);
  background-color: var(--field-surface);
  color: inherit;
  font: inherit;
}
.timeline { border-left: 2px solid var(--accent-soft); padding-left: 8px; }
.significance { margin-top: 8px; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>

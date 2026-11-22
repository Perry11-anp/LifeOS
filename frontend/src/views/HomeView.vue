<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { addAction, readTodayActions } from '../api'
import type { Action, DailyActions } from '../api'
import ActionRow from '../components/ActionRow.vue'

const day = ref<DailyActions>()
const draft = ref('')
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const saveError = ref('')
const saveNotice = ref('')
let lastVisibleDay = new Date().toDateString()

const dateFormatter = new Intl.DateTimeFormat('zh-CN', {
  dateStyle: 'full',
  timeZone: 'UTC',
})

const formattedDate = computed(() =>
  day.value ? dateFormatter.format(new Date(`${day.value.date}T00:00:00Z`)) : '',
)
const completedCount = computed(
  () => day.value?.actions.filter((action) => action.completed).length ?? 0,
)

async function loadToday() {
  loading.value = true
  loadError.value = ''

  try {
    day.value = await readTodayActions()
  } catch (error) {
    loadError.value = (error as Error).message
  } finally {
    loading.value = false
  }
}

async function submitAction() {
  const title = draft.value.trim()
  if (saving.value || !day.value || !title) return

  saving.value = true
  saveError.value = ''
  saveNotice.value = ''
  try {
    const action = await addAction(title)
    draft.value = ''
    saveNotice.value = `已添加「${action.title}」。`
    if (day.value.date === action.date) {
      day.value.actions.push(action)
    } else {
      day.value = { date: action.date, actions: [action] }
      await loadToday()
    }
  } catch (error) {
    saveError.value = (error as Error).message
  } finally {
    saving.value = false
  }
}

function replaceAction(updated: Action) {
  if (!day.value) return
  const index = day.value.actions.findIndex((action) => action.id === updated.id)
  if (index !== -1) day.value.actions[index] = updated
}

function refreshAfterDayChange() {
  const localDay = new Date().toDateString()
  if (document.visibilityState === 'visible' && localDay !== lastVisibleDay) {
    lastVisibleDay = localDay
    void loadToday()
  }
}

onMounted(() => {
  void loadToday()
  document.addEventListener('visibilitychange', refreshAfterDayChange)
})
onUnmounted(() => {
  document.removeEventListener('visibilitychange', refreshAfterDayChange)
})
</script>

<template>
  <header class="page-header">
    <time v-if="day" :datetime="day.date">{{ formattedDate }}</time>
    <h1>今日计划</h1>
  </header>

  <p v-if="loading && !day" class="loading" role="status">正在读取今日计划…</p>
  <div v-if="loadError" class="load-error">
    <p class="error-message" role="alert">{{ loadError }}</p>
    <button type="button" class="secondary-button" :disabled="loading" @click="loadToday">
      重新加载
    </button>
  </div>

  <section v-if="day" class="panel day-panel" aria-label="今日事项">
    <form class="add-form" @submit.prevent="submitAction">
      <label for="action-title">事项名称</label>
      <div class="form-controls">
        <input
          id="action-title"
          v-model="draft"
          type="text"
          maxlength="200"
          autocomplete="off"
          placeholder="接下来要做什么？"
          :readonly="saving"
        />
        <button type="submit" class="primary-button" :disabled="saving || !draft.trim()">
          {{ saving ? '正在添加…' : '添加事项' }}
        </button>
      </div>
      <p v-if="saveError" class="error-message" role="alert">{{ saveError }}</p>
      <p class="sr-only" role="status">{{ saveNotice }}</p>
    </form>

    <div v-if="day.actions.length" class="action-list">
      <div class="action-list-header">
        <h2>事项</h2>
        <p>{{ day.actions.length - completedCount }} 项待完成 · {{ completedCount }} 项已完成</p>
      </div>
      <ul>
        <ActionRow
          v-for="action in day.actions"
          :key="action.id"
          :action="action"
          @updated="replaceAction"
        />
      </ul>
    </div>
    <p v-else class="empty-message">今天还没有事项。</p>
  </section>
</template>

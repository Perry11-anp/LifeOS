<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import AppIcon from '../../components/AppIcon.vue'
import { patchPlannedAction, readPractice } from '../../planning'
import type { Action } from '../../api'

const props = defineProps<{ monthGoalId: number }>()
const emit = defineEmits<{ changed: [action: Action] }>()
const actions = ref<Action[]>()
const chosen = ref<number>()
const busy = ref(false)
const error = ref('')
const attached = computed(() => actions.value?.filter((action) => action.monthGoalId === props.monthGoalId) ?? [])
const candidates = computed(() => actions.value?.filter((action) => action.monthGoalId !== props.monthGoalId) ?? [])

async function perform(operation: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await operation()
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

function load() {
  if (!actions.value) void perform(async () => { actions.value = (await readPractice()).actions })
}

function setLink(actionId: number, monthGoalId: number | null) {
  void perform(async () => {
    const updated = await patchPlannedAction(actionId, { monthGoalId })
    actions.value = actions.value?.map((action) => action.id === updated.id ? updated : action)
    chosen.value = undefined
    emit('changed', updated)
  })
}
</script>

<template>
  <details class="planning-subsection" @toggle="load">
    <summary>关联已有练习</summary>
    <p v-if="busy && !actions" role="status">正在读取练习…</p>
    <template v-if="actions">
      <ul v-if="attached.length" class="planning-action-list">
        <li v-for="action in attached" :key="action.id" class="planning-header">
          <RouterLink :to="{ name: 'practice', query: { action: action.id } }">{{ action.title }} · {{ action.date }}</RouterLink>
          <button
            class="icon-button row-icon" type="button" :disabled="busy" :aria-label="'解除练习关联：' + action.title"
            data-tooltip="解除关联" @click="setLink(action.id, null)"
          ><AppIcon name="linkOff" /></button>
        </li>
      </ul>
      <form v-if="candidates.length" class="planning-form" @submit.prevent="chosen !== undefined && setLink(chosen, monthGoalId)">
        <label>已有练习
          <select v-model="chosen" :disabled="busy">
            <option :value="undefined" disabled>选择练习</option>
            <option v-for="action in candidates" :key="action.id" :value="action.id">
              {{ action.date }} · {{ action.title }}{{ action.monthGoalId ? '（替换原月目标）' : '' }}
            </option>
          </select>
        </label>
        <div class="planning-actions">
          <button class="secondary-button" type="submit" :disabled="busy || chosen === undefined">保存练习关联</button>
        </div>
      </form>
      <p v-else class="planning-meta">暂无可关联的其他练习。</p>
    </template>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <button v-if="error && !actions" class="secondary-button" type="button" @click="load">重新读取练习</button>
  </details>
</template>

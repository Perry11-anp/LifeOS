<script setup lang="ts">
import { ref, useId } from 'vue'
import { RouterLink } from 'vue-router'
import { activityLink, deleteOccurrence, saveOccurrence } from '../health'
import type { HealthActivity } from '../health'
import AppIcon from './AppIcon.vue'
import DeleteRecordButton from './DeleteRecordButton.vue'
import HomeSourceLink from './HomeSourceLink.vue'

const props = defineProps<{
  activity: HealthActivity; showLink?: boolean; selected?: boolean; returnToPlan?: boolean; planDate?: string
}>()
const emit = defineEmits<{ updated: [activity: HealthActivity] }>()
const editing = ref<'result' | 'date'>()
const date = ref('')
const minutes = ref<number | string>('')
const error = ref('')
const saving = ref(false)
const moreOpen = ref(false)
const actionsId = useId()

function open(mode: 'result' | 'date') {
  editing.value = mode
  date.value = mode === 'result' ? props.activity.performedOn ?? props.activity.date : props.activity.date
  minutes.value = props.activity.minutes ?? ''
  error.value = ''
}

async function submit() {
  if (saving.value) return
  saving.value = true
  error.value = ''
  try {
    const updated = await saveOccurrence(props.activity, editing.value === 'date'
      ? { date: date.value }
      : { performedOn: date.value, minutes: Number(minutes.value) })
    editing.value = undefined
    emit('updated', updated)
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    saving.value = false
  }
}

async function removeActivity() {
  const updated = await deleteOccurrence(props.activity, props.activity.minutes === null ? 'delete-occurrence' : 'delete-result')
  editing.value = undefined
  emit('updated', updated)
}
</script>

<template>
  <li class="action-row" :aria-current="selected ? 'true' : undefined">
    <div class="health-action">
      <div>
        <p class="action-title" :class="{ completed: activity.minutes !== null }">{{ activity.name }}</p>
        <p class="action-source">
          健康管理 · {{ activity.minutes === null ? '待完成' : `已完成 · ${activity.minutes} 分钟` }}
          <span v-if="activity.originalDate !== activity.date"> · 原定 {{ activity.originalDate }}</span>
        </p>
      </div>
      <div class="health-buttons" role="group" aria-label="运动操作">
        <div :id="actionsId" class="action-buttons row-optional" :class="{ expanded: moreOpen }">
          <HomeSourceLink
            v-if="showLink && returnToPlan"
            :id="`daily-source-health-${activity.scheduleId}-${activity.originalDate}`"
            class="link-action"
            :to="activityLink(activity)"
            :plan-date="planDate"
          >查看来源<AppIcon name="chevronRight" /></HomeSourceLink>
          <RouterLink v-else-if="showLink" class="link-action" :to="activityLink(activity)">
            查看来源<AppIcon name="chevronRight" />
          </RouterLink>
          <button class="secondary-button" type="button" :disabled="saving" @click="open('date')">改期</button>
          <DeleteRecordButton
            :label="activity.minutes === null ? '删除本次运动' : '删除运动结果'"
            :details="activity.minutes === null ? '只移除这一天的安排。' : '本次运动会恢复为待完成。'"
            :disabled="saving" :remove="removeActivity"
          />
        </div>
        <div class="action-buttons">
          <button class="primary-button" type="button" :disabled="saving" @click="open('result')">
            {{ activity.minutes === null ? '完成运动' : '更正运动结果' }}
          </button>
          <button
            type="button" class="icon-button row-more" :aria-expanded="moreOpen" :aria-controls="actionsId"
            :aria-label="moreOpen ? '收起运动操作' : '更多运动操作'" @click="moreOpen = !moreOpen"
          ><AppIcon name="more" /></button>
        </div>
      </div>
    </div>
    <form v-if="editing" class="planning-form" @submit.prevent="submit">
      <label>{{ editing === 'result' ? '实际运动日期' : '新的运动日期' }}<input v-model="date" type="date" required /></label>
      <label v-if="editing === 'result'">实际时长（分钟）
        <input v-model.number="minutes" type="number" min="1" max="1440" step="1" required />
      </label>
      <div class="planning-wide planning-actions">
        <button class="primary-button" type="submit" :disabled="saving">{{ editing === 'result' ? '保存运动结果' : '保存运动改期' }}</button>
        <button class="secondary-button" type="button" :disabled="saving" @click="editing = undefined; error = ''">取消</button>
      </div>
    </form>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </li>
</template>

<style scoped>
.health-action { display: flex; align-items: center; justify-content: space-between; gap: var(--space-2); flex-wrap: wrap; }
.health-buttons { display: flex; align-items: center; flex-wrap: wrap; gap: var(--space-1); }

@media (hover: none) {
  .health-action { display: grid; grid-template-columns: minmax(0, 1fr) auto; }
  .health-buttons { display: contents; }
  .health-buttons .action-buttons.expanded { grid-row: 2; grid-column: 1 / -1; justify-content: flex-start; }
}
[aria-current="true"] {
  padding-inline: var(--space-3);
  border-radius: var(--radius-control);
  background: var(--active);
}
</style>

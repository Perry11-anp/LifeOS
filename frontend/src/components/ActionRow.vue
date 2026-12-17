<script setup lang="ts">
import { computed, nextTick, ref, useId } from 'vue'
import { RouterLink } from 'vue-router'
import { currentActionLink, saveActionLink, updateAction } from '../api'
import type { Action, PracticeResult } from '../api'
import { actionDetailLink, patchPlannedAction } from '../planning'
import AppIcon from './AppIcon.vue'
import RowMoreButton from './RowMoreButton.vue'
import PracticeResultForm from './PracticeResultForm.vue'
import ActionSourceEditor from './ActionSourceEditor.vue'
import DeleteRecordButton from './DeleteRecordButton.vue'
import HomeSourceLink from './HomeSourceLink.vue'

const props = defineProps<{
  action: Action; hideSource?: boolean; showDate?: boolean; canEditSource?: boolean; canUnlink?: boolean
  returnToPlan?: boolean; planDate?: string
}>()
const emit = defineEmits<{ updated: [action: Action]; deleted: [id: number] }>()

const editing = ref<'title' | 'date' | 'result' | 'source'>()
const draft = ref('')
const newDate = ref('')
const pending = ref(false)
const errorMessage = ref('')
const editInput = ref<HTMLInputElement>()
const editButton = ref<HTMLButtonElement>()
const moreOpen = ref(false)
const actionsId = useId()
const detailLink = computed(() => actionDetailLink(props.action))
const sourceLabels = {
  temporary: '临时事项', plan: '年度计划', practice: '刻意练习', project: '事业发展 · 项目',
  contact: '事业发展 · 人脉', learning: '终身学习', hobby: '兴趣爱好',
}
const completionLabel = computed(() => {
  const { title, kind, completed } = props.action
  if (!completed) return `为「${title}」标记完成`
  return kind === 'practice' ? `「${title}」已完成` : `将「${title}」恢复为待完成`
})
const deletionDetails = computed(() => {
  switch (props.action.kind) {
    case 'plan': return '该行动也会从关联月目标和年度看板移除。'
    case 'practice': return '对应练习安排或练习结果也会移除。'
    case 'project': return '若它是项目当前下一步，项目会保留下一步内容，并清除执行日期。'
    case 'contact': return '已有沟通记录会保留，相关跟进事项会移除。'
    case 'learning':
    case 'hobby': return '该行动会同时从来源页和每日计划移除。'
  }
})

async function startEdit() {
  draft.value = props.action.title
  editing.value = 'title'
  errorMessage.value = ''
  await nextTick()
  editInput.value?.focus()
  editInput.value?.select()
}

async function closeEdit() {
  editing.value = undefined
  errorMessage.value = ''
  await nextTick()
  editButton.value?.focus()
}

async function save(update: Parameters<typeof updateAction>[1]) {
  if (pending.value) return false

  pending.value = true
  errorMessage.value = ''
  try {
    const updated = await updateAction(props.action.id, update)
    emit('updated', updated)
    return true
  } catch (error) {
    errorMessage.value = (error as Error).message
    return false
  } finally {
    pending.value = false
  }
}

async function saveTitle() {
  const title = draft.value.trim()
  if (title && (await save({ title }))) await closeEdit()
}

function startReschedule() {
  newDate.value = props.action.date
  errorMessage.value = ''
  editing.value = 'date'
}

async function reschedule() {
  if (newDate.value && (await save({ date: newDate.value }))) await closeEdit()
}

function startPracticeResult() {
  errorMessage.value = ''
  editing.value = 'result'
}

async function savePracticeResult(result: PracticeResult) {
  const updated = await patchPlannedAction(props.action.id, { result })
  emit('updated', updated)
  await closeEdit()
}

function toggleCompletion() {
  if (pending.value) return
  if (props.action.kind === 'practice') startPracticeResult()
  else void save({ completed: !props.action.completed })
}

function startSourceEdit() {
  errorMessage.value = ''
  editing.value = 'source'
}

function sourceSaved(action: Action) {
  emit('updated', action)
  void closeEdit()
}

async function unlink() {
  if (pending.value) return
  pending.value = true
  errorMessage.value = ''
  try {
    emit('updated', await saveActionLink(props.action.id, { kind: 'temporary' }, currentActionLink(props.action)))
  } catch (cause) {
    errorMessage.value = (cause as Error).message
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <li class="action-row">
    <form v-if="editing === 'title'" class="edit-form" @submit.prevent="saveTitle">
      <label :for="`edit-action-${action.id}`">修改事项名称</label>
      <div class="form-controls">
        <input
          :id="`edit-action-${action.id}`"
          ref="editInput"
          v-model="draft"
          type="text"
          maxlength="200"
          autocomplete="off"
          :readonly="pending"
        />
        <button type="submit" class="primary-button" :disabled="pending || !draft.trim()">
          {{ pending ? '正在保存…' : '保存更正' }}
        </button>
        <button type="button" class="secondary-button" :disabled="pending" @click="closeEdit">
          取消
        </button>
      </div>
    </form>
    <form v-else-if="editing === 'date'" class="edit-form" @submit.prevent="reschedule">
      <label :for="`reschedule-${action.id}`">新的执行日期</label>
      <div class="form-controls">
        <input :id="`reschedule-${action.id}`" v-model="newDate" type="date" required :readonly="pending" />
        <button class="primary-button" type="submit" :disabled="pending || !newDate || newDate === action.date">
          保存改期
        </button>
        <button class="secondary-button" type="button" :disabled="pending" @click="closeEdit">取消</button>
      </div>
    </form>
    <PracticeResultForm
      v-else-if="editing === 'result'"
      :date="action.result?.practicedOn ?? action.date"
      :result="action.result"
      :save="savePracticeResult"
      @cancel="closeEdit"
    />
    <ActionSourceEditor
      v-else-if="editing === 'source'"
      :action="action"
      @updated="sourceSaved"
      @cancelled="closeEdit"
    />
    <div v-else class="action-controls">
      <label class="action-completion">
        <input
          class="action-checkbox"
          type="checkbox"
          :checked="action.completed"
          :aria-disabled="pending"
          :disabled="action.kind === 'practice' && action.completed"
          :aria-label="completionLabel"
          @click.prevent="toggleCompletion"
        />
      </label>
      <div class="action-details">
        <p class="action-title" :class="{ completed: action.completed }">{{ action.title }}</p>
        <p class="action-source">
          {{ sourceLabels[action.kind ?? 'temporary'] }}
          <span v-if="action.result"> · {{ action.result.minutes }} 分钟</span>
          <span v-if="showDate"> · <time :datetime="action.date">{{ action.date }}</time></span>
        </p>
      </div>
      <RowMoreButton :expanded="moreOpen" label="事项操作" :controls="actionsId" @toggle="moreOpen = !moreOpen" />
      <div :id="actionsId" class="action-buttons row-optional" :class="{ expanded: moreOpen }" role="group" aria-label="事项操作">
        <HomeSourceLink
          v-if="detailLink && !hideSource && returnToPlan"
          :id="`daily-source-action-${action.id}`"
          class="link-action"
          :to="detailLink"
          :plan-date="planDate"
        >查看来源<AppIcon name="chevronRight" /></HomeSourceLink>
        <RouterLink v-else-if="detailLink && !hideSource" class="link-action" :to="detailLink">
          查看来源<AppIcon name="chevronRight" />
        </RouterLink>
        <button
          v-if="action.kind === 'practice' && action.completed"
          type="button" class="icon-button" aria-label="更正练习结果" data-tooltip="更正练习结果" @click="startPracticeResult"
        ><AppIcon name="clipboard" /></button>
        <button
          type="button" class="icon-button" aria-label="改期" data-tooltip="改期" :disabled="pending" @click="startReschedule"
        ><AppIcon name="calendarEdit" /></button>
        <button
          v-if="action.kind !== 'contact'" ref="editButton"
          type="button" class="icon-button" aria-label="更正" data-tooltip="更正" :disabled="pending" @click="startEdit"
        ><AppIcon name="edit" /></button>
        <div class="action-buttons-end">
          <button
            v-if="canEditSource && (action.kind !== 'contact' || !action.completed)"
            type="button" class="icon-button" aria-label="设置关联" data-tooltip="设置关联" :disabled="pending" @click="startSourceEdit"
          ><AppIcon name="link" /></button>
          <button
            v-if="canUnlink"
            type="button" class="icon-button" aria-label="解除事项关联" data-tooltip="解除事项关联" :disabled="pending" @click="unlink"
          ><AppIcon name="linkOff" /></button>
          <DeleteRecordButton
            resource="actions"
            :id="action.id"
            label="删除事项"
            :name="action.title"
            :details="deletionDetails"
            :disabled="pending"
            @deleted="emit('deleted', action.id)"
          />
        </div>
      </div>
    </div>
    <p v-if="errorMessage" class="error-message" role="alert">{{ errorMessage }}</p>
  </li>
</template>

<style scoped>
/* The label around the 20px box is the 24px target; the negative margin keeps the row where it was. */
.action-completion {
  display: grid;
  place-items: center;
  margin: -2px;
  padding: 2px;
}

@media (width < 768px) {
  .action-completion {
    min-width: var(--touch-target);
    min-height: var(--touch-target);
    margin: 0;
  }

  .action-checkbox {
    width: var(--space-6);
    height: var(--space-6);
  }
}

@container (max-width: 520px) {
  .action-controls {
    grid-template-columns: auto minmax(0, 1fr);
    row-gap: var(--space-1);
  }

  .action-buttons {
    grid-column: 1 / -1;
    justify-content: flex-start;
  }
}

@media (hover: none) {
  .action-controls {
    grid-template-columns: auto minmax(0, 1fr) auto;
  }

  /* Opened actions line up under the more button that revealed them. */
  .action-buttons {
    grid-column: 1 / -1;
    justify-content: flex-end;
  }
}
</style>

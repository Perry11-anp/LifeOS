<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { actionLinkOptions, actionSourceLabels, currentActionLink, saveActionLink } from '../api'
import type { Action, ActionSourceKind } from '../api'
import { patchPlannedAction } from '../planning'

const props = defineProps<{ action: Action }>()
const emit = defineEmits<{ updated: [action: Action]; cancelled: [] }>()
const kind = props.action.kind ?? 'temporary'
const expected = currentActionLink(props.action)
const kinds = Object.keys(actionSourceLabels) as ActionSourceKind[]
const current = !expected ? '' : expected.kind === 'temporary' ? 'temporary' : `${expected.kind}:${expected.sourceId}`
const selected = ref(current)
const skillId = ref(props.action.skillId ?? 0)
const monthGoalId = ref(props.action.monthGoalId ?? null)
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const options = ref<Awaited<ReturnType<typeof actionLinkOptions>>>()
const groups = computed(() => kinds.map((kind) => ({ kind, options: options.value?.sources[kind] ?? [] })))
const changed = computed(() => kind === 'practice'
  ? Boolean(skillId.value) && (skillId.value !== props.action.skillId || monthGoalId.value !== (props.action.monthGoalId ?? null))
  : selected.value !== current)

onMounted(async () => {
  try {
    options.value = await actionLinkOptions()
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    loading.value = false
  }
})

async function submit() {
  if (saving.value || !changed.value) return
  saving.value = true
  error.value = ''
  try {
    const [chosenKind, id] = selected.value.split(':')
    const saved = kind === 'practice'
      ? await patchPlannedAction(props.action.id, { skillId: skillId.value, monthGoalId: monthGoalId.value })
      : await saveActionLink(props.action.id, chosenKind === 'temporary'
        ? { kind: 'temporary' }
        : { kind: chosenKind as ActionSourceKind, sourceId: Number(id) }, expected)
    emit('updated', saved)
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form class="planning-form" @submit.prevent="submit">
    <p class="planning-wide action-title">{{ action.title }}</p>
    <p v-if="loading" role="status">正在读取可关联记录…</p>
    <template v-else-if="options && kind === 'practice'">
      <label>
        关联技能
        <select v-model="skillId" :disabled="saving" required>
          <option v-for="skill in options.skills" :key="skill.id" :value="skill.id">{{ skill.name }}</option>
        </select>
      </label>
      <label>
        关联月目标
        <select v-model="monthGoalId" :disabled="saving">
          <option :value="null">无关联</option>
          <option v-for="goal in options.sources.plan" :key="goal.id" :value="goal.id">{{ goal.label }}</option>
        </select>
      </label>
    </template>
    <label v-else-if="options">
      事项来源
      <select v-model="selected" :disabled="saving" required>
        <option :value="current" v-if="kind === 'plan' && action.monthGoalId == null" disabled>年度计划 · 未关联月目标</option>
        <option value="temporary">临时事项（无关联）</option>
        <template v-for="group in groups" :key="group.kind">
          <optgroup v-if="group.options.length" :label="actionSourceLabels[group.kind]">
            <option
              v-for="option in group.options"
              :key="option.id"
              :value="`${group.kind}:${option.id}`"
              :disabled="Boolean(option.actionId && option.actionId !== action.id) || (group.kind === 'contact' && action.completed)"
            >{{ option.label }}</option>
          </optgroup>
        </template>
      </select>
    </label>
    <div class="planning-actions">
      <button v-if="options" class="primary-button" type="submit" :disabled="saving || !changed">保存事项关联</button>
      <button class="secondary-button" type="button" :disabled="saving" @click="emit('cancelled')">取消</button>
    </div>
    <p v-if="error" class="error-message planning-wide" role="alert">{{ error }}</p>
  </form>
</template>

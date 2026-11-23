<script setup lang="ts">
import { computed, ref } from 'vue'
import { actionLinkOptions, saveActionLink } from '../api'
import type { ActionLink } from '../api'

const props = withDefaults(defineProps<{
  source: Exclude<ActionLink, { kind: 'temporary' }>
  linkedActionId?: number | null
  pendingOnly?: boolean
  allowLink?: boolean
  disabled?: boolean
}>(), { allowLink: true })
const emit = defineEmits<{ updated: [] }>()

const open = ref(false)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const selected = ref<number | null>(null)
const options = ref<Awaited<ReturnType<typeof actionLinkOptions>>>()
const candidates = computed(() => options.value?.actions.filter((action) => !props.pendingOnly || !action.completed) ?? [])

async function choose() {
  open.value = true
  loading.value = true
  error.value = ''
  selected.value = null
  try {
    options.value = await actionLinkOptions()
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    loading.value = false
  }
}

async function save(id: number, link: ActionLink) {
  if (saving.value || props.disabled) return
  saving.value = true
  error.value = ''
  try {
    await saveActionLink(id, link, link.kind === 'temporary' ? props.source : { kind: 'temporary' })
    open.value = false
    emit('updated')
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div>
    <div v-if="!open" class="planning-controls">
      <button v-if="allowLink" class="secondary-button" type="button" :disabled="saving || disabled" @click="choose">
        关联已有每日事项
      </button>
      <button
        v-if="linkedActionId"
        class="secondary-button"
        type="button"
        :disabled="saving || disabled"
        @click="save(linkedActionId, { kind: 'temporary' })"
      >
        解除事项关联
      </button>
    </div>
    <form v-else class="planning-form" @submit.prevent="selected !== null && save(selected, source)">
      <p v-if="loading" class="planning-meta" role="status">正在读取可关联事项…</p>
      <label v-else-if="candidates.length">
        已有每日事项
        <select v-model="selected" :disabled="saving || disabled" required>
          <option :value="null" disabled>请选择</option>
          <option v-for="action in candidates" :key="action.id" :value="action.id">
            {{ action.date }} · {{ action.title }}
          </option>
        </select>
      </label>
      <p v-else-if="!error" class="planning-meta">暂无可关联的临时事项。</p>
      <div class="planning-actions">
        <button v-if="candidates.length && !loading" class="primary-button" type="submit" :disabled="saving || disabled || selected === null">
          保存事项关联
        </button>
        <button class="secondary-button" type="button" :disabled="saving" @click="open = false; error = ''">取消</button>
      </div>
    </form>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

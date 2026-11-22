<script setup lang="ts">
import { ref } from 'vue'
import type { PracticeResult } from '../api'
import PracticeResultFields from './PracticeResultFields.vue'
import { practiceResultDraft, practiceResultFrom } from './practice-form'

const props = withDefaults(defineProps<{
  date: string
  result?: PracticeResult | null
  save: (draft: PracticeResult) => Promise<void>
  submitLabel?: string
  disabled?: boolean
}>(), { submitLabel: '保存练习' })
const emit = defineEmits<{ cancel: []; pendingChange: [pending: boolean] }>()

const draft = ref(practiceResultDraft(props.date, props.result))
const pending = ref(false)
const error = ref('')

async function submit() {
  if (pending.value || props.disabled) return
  pending.value = true
  emit('pendingChange', true)
  error.value = ''
  try {
    await props.save(practiceResultFrom(draft.value))
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    pending.value = false
    emit('pendingChange', false)
  }
}
</script>

<template>
  <form class="result-form" aria-label="练习结果" @submit.prevent="submit">
    <fieldset :disabled="pending || disabled">
      <PracticeResultFields v-model="draft" />
      <p v-if="error" role="alert" class="error-message">{{ error }}</p>
      <div class="result-buttons">
        <button type="submit" class="primary-button">{{ pending ? '正在保存…' : submitLabel }}</button>
        <button type="button" class="secondary-button" @click="emit('cancel')">取消</button>
      </div>
    </fieldset>
  </form>
</template>

<style scoped>
.result-form {
  margin-top: 14px;
}

fieldset {
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

.result-buttons {
  display: flex;
  gap: 8px;
  margin-top: 14px;
}

.error-message {
  margin-top: 10px;
}
</style>

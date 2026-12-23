<script setup lang="ts">
import { ref } from 'vue'
import type { PracticeResult } from '@/api'
import { FormDialog } from '@/components/ui/dialog'
import { t } from '@/i18n'
import PracticeResultFields from './PracticeResultFields.vue'
import { practiceResultDraft, practiceResultFrom } from './practice-form'

const props = defineProps<{
  name: string
  date: string
  result?: PracticeResult | null
  save: (draft: PracticeResult) => Promise<void>
  disabled?: boolean
}>()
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
  <FormDialog
    open :title="t(result ? 'practice.correctResult' : 'practice.complete')" :submit-label="t('practice.save')" :submit-disabled="disabled"
    :busy="pending" :error="error" @submit="submit" @close="emit('cancel')"
  >
    <p class="text-muted-foreground">{{ name }}</p>
    <PracticeResultFields v-model="draft" autofocus-minutes />
  </FormDialog>
</template>

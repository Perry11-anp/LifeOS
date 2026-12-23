<script setup lang="ts">
import { FormDialog } from '@/components/ui/dialog'
import { t } from '@/i18n'
import PracticeResultFields from './PracticeResultFields.vue'
import type { PracticeResultDraft } from './practice-form'

const draft = defineModel<PracticeResultDraft>({ required: true })
defineProps<{ name: string; correcting: boolean; error?: string }>()
const emit = defineEmits<{ submit: []; close: [] }>()
</script>

<template>
  <FormDialog open :title="t(correcting ? 'practice.correctResult' : 'practice.complete')" :submit-label="t('practice.save')" :error="error" @submit="emit('submit')" @close="emit('close')">
    <p class="text-muted-foreground">{{ name }}</p>
    <PracticeResultFields v-model="draft" autofocus-minutes />
  </FormDialog>
</template>

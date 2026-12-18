<script setup lang="ts">
import { practiceMinutesLimit } from './practice-form'
import type { PracticeResultDraft } from './practice-form'

const model = defineModel<PracticeResultDraft>({ required: true })
</script>

<template>
  <div class="result-fields">
    <label>
      实际练习日期
      <input v-model="model.practicedOn" type="date" required />
    </label>
    <label>
      实际时长（分钟）
      <input
        v-model.number="model.minutes"
        type="number"
        min="1"
        :max="practiceMinutesLimit"
        required
        inputmode="numeric"
      />
    </label>
    <label class="full-width">
      练习反馈
      <textarea v-model="model.feedback" rows="3" maxlength="2000"></textarea>
    </label>
    <label class="full-width">
      下次改进点
      <textarea v-model="model.nextStep" rows="2" maxlength="2000"></textarea>
    </label>
  </div>
</template>

<style scoped>
.result-fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
}

label {
  display: grid;
  align-content: start;
  gap: 8px;
  color: var(--ink);
  font-size: var(--text-small);
  font-weight: 600;
}

input, textarea {
  width: 100%;
}

textarea {
  resize: vertical;
}

.full-width {
  grid-column: 1 / -1;
}

@media (max-width: 520px) {
  .result-fields {
    grid-template-columns: 1fr;
  }
}
</style>

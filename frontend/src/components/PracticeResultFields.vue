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
  gap: 12px;
}

label {
  display: grid;
  align-content: start;
  gap: 6px;
  color: var(--green);
  font-size: 14px;
  font-weight: 650;
}

input, textarea {
  min-width: 0;
  min-height: 40px;
  width: 100%;
  padding: 8px 11px;
  border: 1px solid #bdccbf;
  border-radius: 8px;
  background: #fcfdfa;
  color: #202b23;
  font: inherit;
  font-weight: 400;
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

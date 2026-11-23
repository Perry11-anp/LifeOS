<script setup lang="ts">
import { ref } from 'vue'

defineProps<{
  label: string
  button: string
  choices: { id: number; label: string }[]
  saving: boolean
}>()
const emit = defineEmits<{ move: [id: number] }>()
const selected = ref<number>()
</script>

<template>
  <form v-if="choices.length" class="planning-form planning-subsection" @submit.prevent="selected && emit('move', selected)">
    <label>
      {{ label }}
      <select v-model="selected" :disabled="saving" required>
        <option :value="undefined" disabled>请选择</option>
        <option v-for="choice in choices" :key="choice.id" :value="choice.id">{{ choice.label }}</option>
      </select>
    </label>
    <div class="planning-actions">
      <button class="secondary-button" type="submit" :disabled="saving || !choices.some(({ id }) => id === selected)">{{ button }}</button>
    </div>
  </form>
</template>

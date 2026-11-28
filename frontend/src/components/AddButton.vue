<script setup lang="ts">
import AppIcon from './AppIcon.vue'

withDefaults(defineProps<{
  label: string
  text?: boolean
  variant?: 'ghost' | 'secondary' | 'primary'
  disabled?: boolean
}>(), { variant: 'ghost' })
</script>

<template>
  <button
    type="button"
    class="add-button"
    :class="[`add-button--${variant}`, { 'add-button--text': text }]"
    :disabled="disabled"
    :aria-label="text ? undefined : label"
    :data-tooltip="text ? undefined : label"
  >
    <AppIcon name="plus" />
    <span v-if="text">{{ label }}</span>
  </button>
</template>

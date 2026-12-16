<script setup lang="ts">
import AppIcon from './AppIcon.vue'

defineProps<{ expanded: boolean; label: string; controls: string }>()
defineEmits<{ toggle: [] }>()
</script>

<template>
  <button
    type="button" class="icon-button row-more" :aria-expanded="expanded" :aria-controls="controls"
    :aria-label="expanded ? `收起${label}` : `更多${label}`" @click="$emit('toggle')"
  ><AppIcon name="more" /></button>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { t } from '@/i18n'
import Progress from './Progress.vue'

const props = defineProps<{ label: string; completed: number; total: number }>()
const summary = computed(() => t('progress.done', { completed: props.completed, total: props.total }))
</script>

<!-- How much of a set is done, in words and as a bar. Shows nothing for an empty set. -->
<template>
  <div v-if="total" class="grid gap-1">
    <p class="flex flex-wrap justify-between gap-x-2 text-caption"><span class="font-medium">{{ label }}</span><span class="text-muted-foreground tabular-nums">{{ summary }}</span></p>
    <Progress :label="label" :value="completed" :max="total" :text="summary" />
  </div>
</template>

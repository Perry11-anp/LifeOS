<script setup lang="ts">
import { ref, watch } from 'vue'
import { t } from '@/i18n'
import { Input } from '../input'

defineProps<{ required?: boolean; autofocus?: boolean }>()
/** Minutes; '' while both boxes are empty. */
const model = defineModel<number | ''>({ required: true })
const hours = ref<string | number | null>('')
const minutes = ref<string | number | null>('')

watch(model, (value) => {
  if (value === total()) return
  hours.value = value === '' ? '' : Math.floor(value / 60)
  minutes.value = value === '' ? '' : value % 60
}, { immediate: true })
watch([hours, minutes], () => { model.value = total() })

function total() {
  return hours.value === '' && minutes.value === '' ? '' : Number(hours.value || 0) * 60 + Number(minutes.value || 0)
}
</script>

<!-- 7 h 25 min as people say it, kept as 445 minutes. -->
<template>
  <div class="flex gap-2">
    <span class="relative flex-1"><Input v-model="hours" type="number" min="0" max="24" step="1" inputmode="numeric" class="pr-7" :aria-label="t('unit.hourName')" :required="required && !minutes" :autofocus="autofocus || undefined" /><span class="pointer-events-none absolute inset-y-0 right-2 my-auto h-4 text-muted-foreground">{{ t('unit.hourName') }}</span></span>
    <span class="relative flex-1"><Input id="" v-model="minutes" type="number" min="0" max="59" step="1" inputmode="numeric" class="pr-7" :aria-label="t('unit.minuteName')" /><span class="pointer-events-none absolute inset-y-0 right-2 my-auto h-4 text-muted-foreground">{{ t('unit.minuteName') }}</span></span>
  </div>
</template>

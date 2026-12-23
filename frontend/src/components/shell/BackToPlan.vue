<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { t } from '@/i18n'
import { dailyPlanSourceKey } from '@/home-source'
import { Button } from '@/components/ui/button'

const route = useRoute()
const router = useRouter()
const returning = ref(false)
watch(() => route.fullPath, () => { returning.value = false })

// Only right after a source was opened from the daily plan; the plan then opens where it was left.
const available = computed(() => {
  if (route.name === 'home') return false
  const origin = router.options.history.state.back
  return router.options.history.state[dailyPlanSourceKey] === true
    && typeof origin === 'string' && router.resolve(origin).name === 'home'
})

function back() {
  returning.value = true
  router.back()
}
</script>

<template>
  <Button v-if="available" variant="ghost" size="sm" icon="arrowLeft" class="text-primary-ink max-md:ml-auto" :disabled="returning" @click="back">{{ t('shell.backToPlan') }}</Button>
</template>

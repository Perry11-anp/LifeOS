<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { dailyPlanSourceKey } from '../home-source'

const route = useRoute()
const router = useRouter()
const returning = ref(false)

const available = computed(() => {
  if (route.name === 'home') return false
  const origin = router.options.history.state.back
  return router.options.history.state[dailyPlanSourceKey] === true
    && typeof origin === 'string' && router.resolve(origin).name === 'home'
})

watch(() => route.fullPath, () => { returning.value = false })

function returnToPlan() {
  if (returning.value) return
  returning.value = true
  router.back()
}
</script>

<template>
  <button
    v-if="available"
    class="home-source-return"
    type="button"
    :disabled="returning"
    @click="returnToPlan"
  >
    <span aria-hidden="true">←</span> 返回计划
  </button>
</template>

<style scoped>
.home-source-return {
  display: inline-flex;
  margin-inline-start: auto;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 44px;
  padding: 4px 8px;
  border: 0;
  border-radius: var(--radius-control);
  background: transparent;
  color: var(--accent-ink);
  font-size: var(--text-small);
  font-weight: 600;
  white-space: nowrap;
}

@media (hover: hover) {
  .home-source-return:hover {
    background: var(--accent-soft);
  }
}

.home-source-return span {
  font-size: var(--subheading-size);
}
</style>

<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import { dailyPlanSourceKey, rememberDailyPlanOrigin } from '../home-source'

defineOptions({ inheritAttrs: false })

const props = defineProps<{ id: string; to: RouteLocationRaw; planDate?: string }>()
const target = computed(() => {
  const location = typeof props.to === 'string' ? { path: props.to } : props.to
  return { ...location, state: { ...location.state, [dailyPlanSourceKey]: true } }
})

function openSource(event: MouseEvent, destination: string, navigate: (event: MouseEvent) => unknown) {
  const link = event.currentTarget as HTMLAnchorElement
  if (!event.defaultPrevented && event.button === 0 && !event.metaKey && !event.ctrlKey
    && !event.shiftKey && !event.altKey && link.target !== '_blank') {
    rememberDailyPlanOrigin(props.planDate, destination, props.id)
  }
  navigate(event)
}
</script>

<template>
  <RouterLink :to="target" custom v-slot="{ href, navigate, route }">
    <a
      v-bind="$attrs"
      :id="id"
      :href="href"
      @click="openSource($event, route.fullPath, navigate)"
    ><slot /></a>
  </RouterLink>
</template>

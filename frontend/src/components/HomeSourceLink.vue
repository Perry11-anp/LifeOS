<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import { Icon } from '@/components/ui/icon'
import { dailyPlanSourceKey, rememberDailyPlanOrigin } from '@/home-source'
import { t } from '@/i18n'

// `id` names the link to come back to. Without one it is an ordinary link that does not offer the way back.
const props = defineProps<{ label: string; to: RouteLocationRaw; id?: string; planDate?: string }>()
const target = computed(() => {
  if (!props.id) return props.to
  const location = typeof props.to === 'string' ? { path: props.to } : props.to
  return { ...location, state: { ...location.state, [dailyPlanSourceKey]: true } }
})

function open(event: MouseEvent, destination: string, navigate: (event: MouseEvent) => unknown) {
  const link = event.currentTarget as HTMLAnchorElement
  if (props.id && !event.defaultPrevented && event.button === 0 && !event.metaKey && !event.ctrlKey
    && !event.shiftKey && !event.altKey && link.target !== '_blank') {
    rememberDailyPlanOrigin(props.planDate, destination, props.id)
  }
  navigate(event)
}
</script>

<!-- Where an item of the plan comes from. From the daily plan it also remembers the place to come back to. -->
<template>
  <span><RouterLink v-slot="{ href, navigate, route }" :to="target" custom>
    <a
      :id="id" :href="href" :aria-label="t('action.openSource', { source: label })"
      class="hit-area focus-ring group/link inline-flex items-center gap-0.5 rounded-full transition-colors hover:text-primary-ink"
      @click="open($event, route.fullPath, navigate)"
    >{{ label }}<Icon name="chevronRight" :size="12" class="transition-[translate] group-hover/link:translate-x-0.5" /></a>
  </RouterLink></span>
</template>

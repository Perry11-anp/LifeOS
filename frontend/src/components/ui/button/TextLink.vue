<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import { Icon } from '../icon'
import type { IconName } from '../icon'

defineProps<{ to: RouteLocationRaw; icon?: IconName }>()
</script>

<!-- A link to a related record, in the line of the text around it. -->
<template>
  <RouterLink :to="to" class="hit-area focus-ring group/link inline-flex max-w-full items-center gap-0.5 rounded-full text-caption text-primary-ink">
    <Icon v-if="icon" :name="icon" class="shrink-0" />
    <span class="underline-offset-4 wrap-anywhere group-hover/link:underline"><slot /></span>
    <Icon name="chevronRight" :size="12" class="shrink-0" />
  </RouterLink>
</template>

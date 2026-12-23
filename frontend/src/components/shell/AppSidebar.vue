<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { t } from '@/i18n'
import { navigation } from '@/navigation'
import { Icon } from '@/components/ui/icon'
import { Tooltip } from '@/components/ui/tooltip'

defineProps<{ open: boolean }>()
const route = useRoute()
const current = computed(() => navigation.findIndex(({ name }) => name === route.name))
</script>

<!-- Folds into a rail as wide as twice the distance from the window edge to an icon's centre, so the icons never move.
     The rows keep their full width inside a clipped box, so labels are covered instead of squeezed. -->
<template>
  <aside
    class="frost-chrome fixed top-[calc(var(--header-height)+var(--safe-top))] bottom-0 left-0 z-20 flex flex-col overflow-hidden border-r border-border pl-(--safe-left) transition-[width] duration-(--duration-slow) ease-glide"
    :class="open ? 'w-[calc(var(--sidebar-width)+var(--safe-left))]' : 'w-[calc(var(--sidebar-rail)+var(--safe-left))]'"
  >
    <nav id="main-navigation" :aria-label="t('shell.mainNavigation')" class="relative grid min-h-0 flex-1 content-start gap-1 overflow-x-hidden overflow-y-auto p-2 scrollbar-none">
      <!-- One glass thumb glides to the current page. -->
      <span
        v-if="current !== -1" aria-hidden="true"
        class="glass absolute top-2 left-2 h-(--control-sm) rounded-full bg-card transition-[translate,width] duration-(--duration-slow) ease-glide"
        :class="open ? 'w-[calc(var(--sidebar-width)-4*var(--unit))]' : 'w-[calc(var(--sidebar-rail)-4*var(--unit))]'"
        :style="{ translate: `0 calc(${current} * (var(--control-sm) + var(--unit)))` }"
      ></span>
      <Tooltip v-for="page in navigation" :key="page.name" :text="t(`nav.${page.name}`)" side="right" :disabled="open">
        <RouterLink
          :to="{ name: page.name }"
          class="focus-ring group relative flex h-(--control-sm) items-center gap-1 rounded-full pl-1 text-body font-medium transition-[width,color,background-color] duration-(--duration-slow) ease-glide"
          :class="[open ? 'w-[calc(var(--sidebar-width)-4*var(--unit))]' : 'w-[calc(var(--sidebar-rail)-4*var(--unit))]', page.name === route.name ? 'text-foreground' : 'text-muted-foreground hover:bg-accent hover:text-foreground']"
        >
          <span class="grid size-4 shrink-0 place-items-center" :class="{ 'text-primary-ink': page.name === route.name }"><Icon :name="page.icon" :filled="page.name === route.name" lively /></span>
          <span class="whitespace-nowrap transition-opacity duration-(--duration)" :class="{ 'opacity-0': !open }">{{ t(`nav.${page.name}`) }}</span>
        </RouterLink>
      </Tooltip>
    </nav>
    <div class="p-2 empty:hidden"><slot /></div>
  </aside>
</template>

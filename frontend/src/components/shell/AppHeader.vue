<script setup lang="ts">
import { computed } from 'vue'
import { t } from '@/i18n'
import { quickCreateActions, useQuickCreateLinks } from '@/quick-create'
import { isPhone } from '@/composables/media'
import { IconButton } from '@/components/ui/button'
import { DropdownMenu } from '@/components/ui/dropdown-menu'
import BackToPlan from './BackToPlan.vue'
import BrandLink from './BrandLink.vue'

defineProps<{ sidebarOpen: boolean }>()
const emit = defineEmits<{ toggleSidebar: [] }>()
const createLink = useQuickCreateLinks()
const createItems = computed(() => quickCreateActions.map(({ label, icon, name }) => ({ label: t(label), icon, to: createLink(name) })))
const shortcut = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘B' : 'Ctrl B'
</script>

<!-- The sidebar button stands where the sidebar's icons stand, so it never moves either. While a dialog holds the page
     still, Reka takes the scrollbar away and says how wide it was; the other end keeps that much room. -->
<template>
  <header class="frost-chrome fixed inset-x-0 top-0 z-30 flex h-[calc(var(--header-height)+var(--safe-top))] items-center gap-2 border-b border-border pt-(--safe-top) pr-[calc(12px+var(--safe-right)+var(--scrollbar-width,0px))] pl-[calc(12px+var(--safe-left))] max-md:px-(--page-gutter)">
    <IconButton
      v-if="!isPhone" icon="sidebar" :label="t(sidebarOpen ? 'shell.collapseSidebar' : 'shell.expandSidebar')" :shortcut="shortcut"
      aria-controls="main-navigation" :aria-expanded="sidebarOpen" @click="emit('toggleSidebar')"
    />
    <BrandLink />
    <BackToPlan />
    <DropdownMenu v-if="!isPhone" :items="createItems">
      <IconButton icon="plus" :label="t('quickCreate.title')" variant="secondary" class="ml-auto" />
    </DropdownMenu>
  </header>
</template>

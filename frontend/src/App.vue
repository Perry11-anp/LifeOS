<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ConfigProvider, TooltipProvider } from 'reka-ui'
import { RouterView, useRoute } from 'vue-router'
import AppHeader from './components/shell/AppHeader.vue'
import AppSidebar from './components/shell/AppSidebar.vue'
import AppTabBar from './components/shell/AppTabBar.vue'
import { ConfirmHost } from './components/ui/confirm'
import { Toaster } from './components/ui/toast'
import { isPhone, isTouch, isWide } from './composables/media'
import { locale, t } from './i18n'
import { preload } from './lazy'
import { readStored, store } from './lib/storage'
import { restoreEventKey } from './settings'

const route = useRoute()

// What the component library itself says to screen readers.
const libraryLabels = computed(() => ({
  calendarLabel: t('date.calendar'), calendarPrev: t('date.previousMonth'), calendarNext: t('date.nextMonth'),
  toastLabel: t('common.notice'), toastViewportLabel: `${t('common.notice')} ({hotkey})`,
}))

const sidebarKey = 'lifeos:sidebar-expanded'

function readSidebar() {
  const value = readStored(sidebarKey)
  return value === 'true' ? true : value === 'false' ? false : null
}

// Without a choice of its own the sidebar is open on wide windows and a rail on narrower ones.
const chosen = ref(readSidebar())
const sidebarOpen = computed(() => chosen.value ?? isWide.value)

function toggleSidebar() {
  chosen.value = !sidebarOpen.value
  store(sidebarKey, String(chosen.value))
}

function pressed(event: KeyboardEvent) {
  if (event.key.toLowerCase() !== 'b' || !(event.ctrlKey || event.metaKey) || event.shiftKey || event.altKey || isPhone.value) return
  event.preventDefault()
  toggleSidebar()
}

function stored(event: StorageEvent) {
  if (event.key === restoreEventKey && event.newValue) window.location.reload()
  if (event.key === sidebarKey || event.key === null) chosen.value = readSidebar()
}

// Turning a tablet swaps the sidebar for the tab bar. Focus inside one moves to the current page in the other.
watch(isPhone, async () => {
  if (!document.activeElement?.closest('nav')) return
  await nextTick()
  document.querySelector<HTMLElement>('nav [aria-current]')?.focus({ preventScroll: true })
}, { flush: 'pre' })

onMounted(() => {
  preload()
  window.addEventListener('storage', stored)
  window.addEventListener('keydown', pressed)
})
onBeforeUnmount(() => {
  window.removeEventListener('storage', stored)
  window.removeEventListener('keydown', pressed)
})
</script>

<template>
  <!-- A dialog leaves room for the scrollbar it takes away. On a touch screen there is none to make up for. -->
  <ConfigProvider :locale="locale" :translations="libraryLabels" :scroll-body="!isTouch">
    <TooltipProvider :delay-duration="500" :skip-delay-duration="400">
      <AppHeader :sidebar-open="sidebarOpen" @toggle-sidebar="toggleSidebar" />
      <AppSidebar v-if="!isPhone" :open="sidebarOpen"><slot name="account" :compact="!sidebarOpen" /></AppSidebar>
      <main
        id="main" tabindex="-1"
        class="pt-[calc(var(--header-height)+var(--safe-top))] pb-[calc(var(--tab-bar-height)+var(--safe-bottom)+24px)] transition-[padding] duration-(--duration-slow) ease-glide md:pr-(--safe-right) md:pb-0"
        :class="sidebarOpen ? 'md:pl-[calc(var(--sidebar-width)+var(--safe-left))]' : 'md:pl-[calc(var(--sidebar-rail)+var(--safe-left))]'"
      >
        <div class="mx-auto grid max-w-(--content-width) gap-4 px-(--page-gutter) py-6 max-md:gap-3 max-md:py-3">
          <RouterView v-slot="{ Component }">
            <component :is="Component">
              <template v-if="route.name === 'settings' && $slots['device-authorization']" #device-authorization><slot name="device-authorization" /></template>
            </component>
          </RouterView>
          <slot v-if="isPhone && route.name === 'more'" name="account" :compact="false" />
        </div>
      </main>
      <AppTabBar v-if="isPhone" />
      <Toaster />
      <ConfirmHost />
    </TooltipProvider>
  </ConfigProvider>
</template>

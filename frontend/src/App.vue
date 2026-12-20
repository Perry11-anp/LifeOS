<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import AppIcon from './components/AppIcon.vue'
import HomeSourceReturn from './components/HomeSourceReturn.vue'
import MobileNavigation from './components/MobileNavigation.vue'
import { navigation } from './navigation'
import { preloadViews } from './router'
import { restoreEventKey } from './settings'

const route = useRoute()
const desktopViewport = window.matchMedia('(min-width: 768px)')
const wideViewport = window.matchMedia('(min-width: 1280px)')
const sidebarPreferenceKey = 'lifeos:sidebar-expanded'
const isMobile = ref(!desktopViewport.matches)
const isWide = ref(wideViewport.matches)
const desktopPreference = ref(readSidebarPreference())
const desktopNavigationOpen = computed(() => desktopPreference.value ?? isWide.value)
const navigationToggle = ref<HTMLButtonElement | null>(null)
const mobileNavigation = ref<InstanceType<typeof MobileNavigation> | null>(null)

function readSidebarPreference(): boolean | null {
  try {
    const value = window.localStorage.getItem(sidebarPreferenceKey)
    return value === 'true' ? true : value === 'false' ? false : null
  } catch {
    return null
  }
}

function toggleNavigation() {
  desktopPreference.value = !desktopNavigationOpen.value
  try {
    window.localStorage.setItem(sidebarPreferenceKey, String(desktopPreference.value))
  } catch {
    // The toggle still works when storage is unavailable.
  }
}

watch(isMobile, async (mobile) => {
  const outgoing = mobile ? '.sidebar, .navigation-toggle' : '.mobile-navigation, .quick-create-sheet'
  const focusWasInNavigation = document.activeElement?.closest(outgoing)
  if (!focusWasInNavigation) return
  await nextTick()
  if (mobile) mobileNavigation.value?.focusCurrent()
  else navigationToggle.value?.focus({ preventScroll: true })
}, { flush: 'pre' })

function syncBreakpoints() {
  isMobile.value = !desktopViewport.matches
  isWide.value = wideViewport.matches
}

function handleStorage(event: StorageEvent) {
  if (event.key === restoreEventKey && event.newValue) window.location.reload()
  if (event.key === sidebarPreferenceKey || event.key === null) {
    desktopPreference.value = readSidebarPreference()
  }
}

onMounted(() => {
  preloadViews()
  window.addEventListener('storage', handleStorage)
  desktopViewport.addEventListener('change', syncBreakpoints)
  wideViewport.addEventListener('change', syncBreakpoints)
})
onUnmounted(() => {
  window.removeEventListener('storage', handleStorage)
  desktopViewport.removeEventListener('change', syncBreakpoints)
  wideViewport.removeEventListener('change', syncBreakpoints)
})
</script>

<template>
  <div class="app-shell" :class="{ 'sidebar-collapsed': !isMobile && !desktopNavigationOpen }">
    <header class="app-header">
      <RouterLink class="brand" :to="{ name: 'home' }" aria-label="LifeOS 首页">
        <span aria-hidden="true" class="brand-mark"></span>
        LifeOS
      </RouterLink>
      <HomeSourceReturn />
      <button
        v-if="!isMobile"
        ref="navigationToggle"
        class="navigation-toggle"
        type="button"
        aria-controls="main-navigation"
        :aria-expanded="desktopNavigationOpen"
        :aria-label="desktopNavigationOpen ? '收起侧栏' : '展开侧栏'"
        :data-tooltip="desktopNavigationOpen ? '收起侧栏' : '展开侧栏'"
        @click="toggleNavigation"
      >
        <AppIcon name="sidebar" />
        <span class="sr-only">{{ desktopNavigationOpen ? '收起侧栏' : '展开侧栏' }}</span>
      </button>
    </header>
    <aside v-if="!isMobile" class="sidebar">
      <nav id="main-navigation" aria-label="主导航">
        <RouterLink
          v-for="page in navigation"
          :key="page.name"
          :to="{ name: page.name }"
          class="navigation-link"
          :data-tooltip="desktopNavigationOpen ? undefined : page.label"
        >
          <AppIcon :name="page.icon" />
          <span class="navigation-label">{{ page.label }}</span>
        </RouterLink>
      </nav>
      <slot name="account" />
    </aside>
    <main class="workspace" :class="{ 'workspace-home': route.name === 'home' }">
      <RouterView v-slot="{ Component }">
        <component :is="Component">
          <template v-if="route.name === 'settings' && $slots['device-authorization']" #device-authorization>
            <slot name="device-authorization" />
          </template>
        </component>
      </RouterView>
      <slot v-if="isMobile && route.name === 'more'" name="account" />
    </main>
    <MobileNavigation v-if="isMobile" ref="mobileNavigation" />
  </div>
</template>

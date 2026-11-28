<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import AppIcon from './components/AppIcon.vue'
import HomeSourceReturn from './components/HomeSourceReturn.vue'
import { navigation } from './router'
import { restoreEventKey } from './settings'

const route = useRoute()
const narrowViewport = window.matchMedia('(max-width: 700px)')
const isNarrow = ref(narrowViewport.matches)
const desktopNavigationOpen = ref(true)
const mobileNavigationOpen = ref(false)
const navigationOpen = computed(() => isNarrow.value ? mobileNavigationOpen.value : desktopNavigationOpen.value)
const showMobileDrawer = computed(() => isNarrow.value && mobileNavigationOpen.value)
const navigationToggle = ref<HTMLButtonElement | null>(null)
const sidebar = ref<HTMLElement | null>(null)

function closeMobileNavigation() {
  if (!showMobileDrawer.value) return
  mobileNavigationOpen.value = false
  nextTick(() => navigationToggle.value?.focus({ preventScroll: true }))
}

function toggleNavigation() {
  if (!isNarrow.value) {
    desktopNavigationOpen.value = !desktopNavigationOpen.value
  } else if (mobileNavigationOpen.value) {
    closeMobileNavigation()
  } else {
    mobileNavigationOpen.value = true
  }
}

function syncNavigationBreakpoint(event: MediaQueryListEvent) {
  const focusWasInSidebar = sidebar.value?.contains(document.activeElement)
  isNarrow.value = event.matches
  mobileNavigationOpen.value = false
  if (!navigationOpen.value && focusWasInSidebar) {
    nextTick(() => navigationToggle.value?.focus({ preventScroll: true }))
  }
}

function reloadAfterRestore(event: StorageEvent) {
  if (event.key === restoreEventKey && event.newValue) window.location.reload()
}

watch(() => route.fullPath, closeMobileNavigation)

onMounted(() => {
  window.addEventListener('storage', reloadAfterRestore)
  narrowViewport.addEventListener('change', syncNavigationBreakpoint)
})
onUnmounted(() => {
  window.removeEventListener('storage', reloadAfterRestore)
  narrowViewport.removeEventListener('change', syncNavigationBreakpoint)
})
</script>

<template>
  <div
    class="app-shell"
    :class="{ 'sidebar-collapsed': !navigationOpen, 'mobile-navigation-open': showMobileDrawer }"
    @keydown.esc="closeMobileNavigation"
  >
    <header class="app-header">
      <RouterLink class="brand" :to="{ name: 'home' }" aria-label="LifeOS 首页" @click="closeMobileNavigation">
        <span aria-hidden="true" class="brand-mark"></span>
        LifeOS
      </RouterLink>
      <HomeSourceReturn />
      <button
        ref="navigationToggle"
        class="navigation-toggle"
        type="button"
        aria-controls="main-navigation"
        :aria-expanded="navigationOpen"
        :aria-label="isNarrow ? '主导航' : navigationOpen ? '收起侧栏' : '展开侧栏'"
        :data-tooltip="isNarrow ? undefined : navigationOpen ? '收起侧栏' : '展开侧栏'"
        @click="toggleNavigation"
      >
        <AppIcon :name="isNarrow ? 'menu' : 'sidebar'" />
        <span class="sr-only">{{ isNarrow ? '主导航' : navigationOpen ? '收起侧栏' : '展开侧栏' }}</span>
      </button>
    </header>
    <div v-if="showMobileDrawer" class="navigation-backdrop" aria-hidden="true" @click="closeMobileNavigation"></div>
    <aside ref="sidebar" class="sidebar" :hidden="isNarrow && !mobileNavigationOpen">
      <nav id="main-navigation" aria-label="主导航">
        <RouterLink
          v-for="page in navigation"
          :key="page.name"
          :to="{ name: page.name }"
          class="navigation-link"
          :data-tooltip="navigationOpen ? undefined : page.label"
          @click="closeMobileNavigation"
        >
          <AppIcon :name="page.icon" />
          <span class="navigation-label">{{ page.label }}</span>
        </RouterLink>
      </nav>
      <slot name="account" />
    </aside>
    <main class="workspace" :class="{ 'workspace-home': route.name === 'home' }" :inert="showMobileDrawer">
      <RouterView />
    </main>
  </div>
</template>

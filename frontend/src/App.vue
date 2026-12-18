<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import AppIcon from './components/AppIcon.vue'
import HomeSourceReturn from './components/HomeSourceReturn.vue'
import MobileNavigation from './components/MobileNavigation.vue'
import { navigation } from './navigation'
import { pageState } from './page/pages'
import { restoreEventKey } from './settings'
import ConfirmDialog from './ui/ConfirmDialog.vue'
import { toastMessage } from './ui/toast'

const route = useRoute()
const desktopViewport = window.matchMedia('(min-width: 768px)')
// From 1024px the sidebar sits beside the page and remembers the reader's choice. Narrower desktops keep the rail
// and open the full sidebar over the page until the next navigation.
const wideViewport = window.matchMedia('(min-width: 1024px)')
const sidebarPreferenceKey = 'lifeos:sidebar-expanded'
const isMobile = ref(!desktopViewport.matches)
const isWide = ref(wideViewport.matches)
const widePreference = ref(readSidebarPreference())
const overlayOpen = ref(false)
const sidebarExpanded = computed(() => isWide.value ? widePreference.value ?? true : overlayOpen.value)
const sidebarOverlay = computed(() => !isWide.value && overlayOpen.value)
const currentPage = computed(() => navigation.find((page) => page.name === route.name))
const sidebar = ref<HTMLElement | null>(null)
const navigationToggle = ref<HTMLButtonElement | null>(null)
const mainContent = ref<HTMLElement | null>(null)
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
  if (!isWide.value) {
    overlayOpen.value = !overlayOpen.value
    return
  }
  widePreference.value = !sidebarExpanded.value
  try {
    window.localStorage.setItem(sidebarPreferenceKey, String(widePreference.value))
  } catch {
    // The toggle still works when storage is unavailable.
  }
}

function closeOverlay(event: PointerEvent | KeyboardEvent) {
  if (!sidebarOverlay.value) return
  if (event instanceof KeyboardEvent) {
    if (event.key !== 'Escape') return
    overlayOpen.value = false
    navigationToggle.value?.focus()
  } else if (!sidebar.value?.contains(event.target as Node)) {
    overlayOpen.value = false
  }
}

function skipToContent() {
  mainContent.value?.focus()
}

// After moving to another page, its title takes focus when the reader came from the navigation or the element they
// used has gone, so keyboard and screen-reader users start at the new content. Pages that place focus themselves,
// such as a record opened from the daily plan, keep it. Query changes within a page move nothing. A module and its
// record pages share one component, so the title is also looked for once the new path has rendered.
let movePageFocus = false
watch(() => route.path, () => {
  movePageFocus = true
  overlayOpen.value = false
  if (pageState.saving === 'saved') pageState.saving = 'idle'
  void nextTick(focusPageTitle)
})

function focusPageTitle() {
  if (!movePageFocus) return
  movePageFocus = false
  const active = document.activeElement
  if (active && active !== document.body && !active.matches('.navigation-link, .mobile-nav-link, .brand')) return
  const title = mainContent.value?.querySelector<HTMLElement>('h1')
  if (!title) return
  title.tabIndex = -1
  title.focus({ preventScroll: true })
}

watch(isMobile, async (mobile) => {
  const outgoing = mobile ? '.sidebar' : '.mobile-navigation, .quick-create-sheet'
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
    widePreference.value = readSidebarPreference()
  }
}

onMounted(() => {
  window.addEventListener('storage', handleStorage)
  document.addEventListener('pointerdown', closeOverlay)
  document.addEventListener('keydown', closeOverlay)
  desktopViewport.addEventListener('change', syncBreakpoints)
  wideViewport.addEventListener('change', syncBreakpoints)
})
onUnmounted(() => {
  window.removeEventListener('storage', handleStorage)
  document.removeEventListener('pointerdown', closeOverlay)
  document.removeEventListener('keydown', closeOverlay)
  desktopViewport.removeEventListener('change', syncBreakpoints)
  wideViewport.removeEventListener('change', syncBreakpoints)
})
</script>

<template>
  <div class="app-shell" :class="{ 'sidebar-collapsed': !isMobile && !sidebarExpanded, 'sidebar-overlay': sidebarOverlay }">
    <button class="skip-link" type="button" @click="skipToContent">跳到正文</button>
    <aside v-if="!isMobile" ref="sidebar" class="sidebar">
      <div class="sidebar-header">
        <RouterLink class="brand" :to="{ name: 'home' }" aria-label="LifeOS 首页">
          <span aria-hidden="true" class="brand-mark"></span>
          LifeOS
        </RouterLink>
        <button
          ref="navigationToggle"
          class="icon-button navigation-toggle"
          type="button"
          aria-controls="main-navigation"
          :aria-expanded="sidebarExpanded"
          :data-tooltip="sidebarExpanded ? '收起侧栏' : '展开侧栏'"
          @click="toggleNavigation"
        >
          <AppIcon name="sidebar" />
          <span class="sr-only">{{ sidebarExpanded ? '收起侧栏' : '展开侧栏' }}</span>
        </button>
      </div>
      <nav id="main-navigation" aria-label="主导航">
        <RouterLink
          v-for="page in navigation"
          :key="page.name"
          :to="{ name: page.name }"
          class="navigation-link"
          :data-tooltip="sidebarExpanded ? undefined : page.label"
          data-tooltip-side="right"
        >
          <span v-if="page.emoji" class="navigation-icon" aria-hidden="true">{{ page.emoji }}</span>
          <AppIcon v-else class="navigation-icon" :name="page.icon" />
          <span class="navigation-label">{{ page.label }}</span>
        </RouterLink>
      </nav>
      <slot name="account" />
    </aside>
    <div class="app-main">
      <header class="app-topbar">
        <RouterLink v-if="isMobile && currentPage && pageState.trail" class="ghost-button" :to="{ name: currentPage.name }">
          <AppIcon name="arrowLeft" />{{ currentPage.label }}
        </RouterLink>
        <RouterLink v-else-if="isMobile" class="brand" :to="{ name: 'home' }" aria-label="LifeOS 首页">
          <span aria-hidden="true" class="brand-mark"></span>
          LifeOS
        </RouterLink>
        <nav v-else-if="currentPage" class="breadcrumb" aria-label="当前位置">
          <ol>
            <li v-if="pageState.trail">
              <RouterLink :to="{ name: currentPage.name, query: route.query }">
                <span v-if="currentPage.emoji" aria-hidden="true">{{ currentPage.emoji }}</span>
                {{ currentPage.label }}
              </RouterLink>
            </li>
            <li v-if="pageState.trail" aria-current="page">
              <span v-if="pageState.trail.icon" aria-hidden="true">{{ pageState.trail.icon }}</span>
              {{ pageState.trail.title }}
            </li>
            <li v-else aria-current="page">
              <span v-if="currentPage.emoji" aria-hidden="true">{{ currentPage.emoji }}</span>
              {{ currentPage.label }}
            </li>
          </ol>
        </nav>
        <HomeSourceReturn />
        <!-- Saving and failures are announced; the passing "saving" and "saved" are only shown. -->
        <div class="topbar-end">
          <p class="save-status" role="status">
            <span v-if="pageState.saving === 'saving'" aria-hidden="true">正在保存…</span>
            <span v-else-if="pageState.saving === 'saved'" aria-hidden="true">已保存</span>
            <template v-else-if="pageState.saving === 'failed'">正文未能保存，正在重试…</template>
          </p>
          <div id="page-actions"></div>
        </div>
      </header>
      <main id="main-content" ref="mainContent" class="workspace" tabindex="-1">
        <RouterView v-slot="{ Component }">
          <component :is="Component" @vue:mounted="focusPageTitle">
            <template v-if="route.name === 'settings' && $slots['device-authorization']" #device-authorization>
              <slot name="device-authorization" />
            </template>
          </component>
        </RouterView>
        <slot v-if="isMobile && route.name === 'more'" name="account" />
      </main>
    </div>
    <MobileNavigation v-if="isMobile" ref="mobileNavigation" />
    <p class="toast" role="status">{{ toastMessage }}</p>
    <ConfirmDialog />
  </div>
</template>

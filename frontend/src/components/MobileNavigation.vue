<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import AppIcon from './AppIcon.vue'
import { quickCreateActions } from '../quick-create'
import { mobileTabs, moreNavigation, morePage } from '../navigation'

const route = useRoute()
const nav = ref<HTMLElement | null>(null)
const sheet = ref<HTMLDialogElement | null>(null)
const sheetOpen = ref(false)
const isMoreSection = computed(() => moreNavigation.some(({ name }) => name === route.name))

function openSheet() {
  if (!sheet.value || sheet.value.open) return
  sheet.value.showModal()
  sheetOpen.value = true
}

function closeSheet() {
  sheet.value?.close()
  sheetOpen.value = false
}

function focusCurrent() {
  nav.value?.querySelector<HTMLElement>('[aria-current]')?.focus({ preventScroll: true })
}

watch(() => route.fullPath, closeSheet)
defineExpose({ focusCurrent })
</script>

<template>
  <nav ref="nav" class="mobile-navigation" aria-label="底部导航">
    <template v-for="(page, index) in mobileTabs" :key="page.name">
      <button
        v-if="index === 2" class="mobile-create" type="button" aria-label="新建"
        aria-haspopup="dialog" aria-controls="quick-create-sheet" :aria-expanded="sheetOpen" @click="openSheet"
      >
        <AppIcon name="plus" :size="24" />
      </button>
      <RouterLink class="mobile-nav-link" :to="{ name: page.name }">
        <AppIcon :name="page.icon" :size="20" />
        <span>{{ page.mobileLabel }}</span>
      </RouterLink>
    </template>
    <RouterLink :to="{ name: morePage.name }" custom v-slot="{ href, navigate, isExactActive }">
      <a
        :href="href" class="mobile-nav-link" :aria-current="isExactActive ? 'page' : isMoreSection ? 'location' : undefined"
        @click="navigate"
      >
        <AppIcon :name="morePage.icon" :size="20" />
        <span>{{ morePage.label }}</span>
      </a>
    </RouterLink>
  </nav>
  <dialog
    id="quick-create-sheet" ref="sheet" class="quick-create-sheet" aria-labelledby="quick-create-title"
    @click.self="closeSheet" @close="sheetOpen = false"
  >
    <div class="quick-create-content">
      <header class="quick-create-header">
        <h2 id="quick-create-title">新建</h2>
        <button type="button" class="icon-button" aria-label="关闭新建" autofocus @click="closeSheet">
          <AppIcon name="x" />
        </button>
      </header>
      <RouterLink
        v-for="action in quickCreateActions" :key="action.label" class="link-action quick-create-link"
        :to="route.name === action.to.name ? { ...action.to, query: { ...route.query, ...action.to.query } } : action.to"
        :replace="route.name === action.to.name"
      >
        <AppIcon :name="action.icon" />
        {{ action.label }}
        <AppIcon class="quick-create-chevron" name="chevronRight" />
      </RouterLink>
    </div>
  </dialog>
</template>

<style scoped>
/* A floating capsule of glass. The nav box still spans the bottom edge and the safe area,
   so content padding and touch targets keep their measurements. */
.mobile-navigation {
  position: fixed;
  z-index: 7;
  inset: auto 0 0;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  align-items: center;
  height: var(--mobile-bar-height);
  padding-block: var(--space-3) calc(var(--space-3) + var(--safe-area-bottom));
  padding-left: max(var(--space-5), var(--safe-area-left));
  padding-right: max(var(--space-5), var(--safe-area-right));
  pointer-events: none;
}

.mobile-navigation::before {
  content: "";
  position: absolute;
  z-index: -1;
  inset: var(--space-2) max(var(--space-3), var(--safe-area-right)) calc(var(--space-2) + var(--safe-area-bottom))
    max(var(--space-3), var(--safe-area-left));
  border-radius: var(--radius-pill);
  background-color: var(--chrome-surface);
  box-shadow:
    var(--glass-rim),
    0 1px 2px rgb(24 24 28 / 8%),
    0 12px 32px -8px rgb(24 24 28 / 22%);
  pointer-events: auto;
}

.mobile-navigation > * {
  pointer-events: auto;
}

.mobile-nav-link {
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 2px;
  min-height: var(--touch-target);
  min-width: var(--touch-target);
  margin-inline: 2px;
  border-radius: var(--radius-pill);
  color: var(--muted);
  font-size: var(--mobile-tab-text);
  line-height: 1;
  text-decoration: none;
  transition:
    color var(--duration-fast) var(--ease),
    background-color var(--duration-fast) var(--ease),
    transform var(--duration) var(--ease-spring);
}

.mobile-nav-link,
.mobile-create,
.quick-create-sheet :is(a, button) {
  -webkit-tap-highlight-color: transparent;
}

.mobile-nav-link[aria-current] {
  background: var(--surface-selected);
  color: var(--accent-ink);
  font-weight: 600;
}

.mobile-nav-link:active {
  transform: scale(0.94);
}

.mobile-create {
  display: grid;
  place-items: center;
  justify-self: center;
  width: var(--space-12);
  height: var(--space-12);
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: var(--tint-sheen), var(--accent);
  box-shadow: var(--tint-rim), 0 1px 2px var(--accent-shadow), 0 8px 18px -6px var(--accent-glow);
  color: var(--on-accent);
  transition: transform var(--duration) var(--ease-spring), filter var(--duration-fast) var(--ease);
}

.mobile-create:active {
  transform: scale(0.92);
  filter: brightness(1.08);
}

@supports (backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px)) {
  .mobile-navigation::before {
    background-color: var(--glass-nav-surface);
    -webkit-backdrop-filter: blur(20px) saturate(180%);
    backdrop-filter: blur(20px) saturate(180%);
  }
}

.quick-create-sheet {
  position: fixed;
  inset: auto 0 0;
  width: min(100%, 32rem);
  max-width: 100%;
  max-height: calc(100dvh - var(--safe-area-top) - var(--space-4));
  margin: 0 auto;
  padding: 0;
  overflow: auto;
  overscroll-behavior: contain;
  border: 0;
  border-radius: var(--radius-2xl) var(--radius-2xl) 0 0;
  background: var(--surface);
  color: var(--ink);
  box-shadow: var(--glass-rim), var(--shadow-float);
}

.quick-create-sheet[open] {
  animation: quick-create-enter var(--duration) var(--ease) both;
}

.quick-create-sheet::backdrop {
  background: var(--modal-backdrop);
}

.quick-create-content {
  display: grid;
  gap: var(--space-1);
  padding-top: var(--space-3);
  padding-bottom: calc(var(--space-4) + var(--safe-area-bottom));
  padding-left: max(var(--space-4), var(--safe-area-left));
  padding-right: max(var(--space-4), var(--safe-area-right));
}

.quick-create-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-inline: var(--space-2) 0;
}

.quick-create-header h2 {
  font-size: var(--heading-size);
  font-weight: 600;
}

.quick-create-content .quick-create-link {
  gap: var(--space-3);
  min-height: var(--space-12);
  padding-inline: var(--space-2);
  color: var(--ink);
  font-size: var(--subheading-size);
}

.quick-create-chevron {
  margin-inline-start: auto;
}

.quick-create-content .quick-create-link:active {
  background: var(--surface-hover);
}

@keyframes quick-create-enter {
  from { transform: translateY(100%); }
  to { transform: translateY(0); }
}

</style>

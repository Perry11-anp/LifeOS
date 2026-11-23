<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { RouterLink, RouterView } from 'vue-router'
import { navigation } from './router'
import { restoreEventKey } from './settings'

const navigationOpen = ref(false)

function reloadAfterRestore(event: StorageEvent) {
  if (event.key === restoreEventKey && event.newValue) window.location.reload()
}

onMounted(() => window.addEventListener('storage', reloadAfterRestore))
onUnmounted(() => window.removeEventListener('storage', reloadAfterRestore))
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <RouterLink class="brand" :to="{ name: 'home' }" aria-label="LifeOS 首页">
        <span aria-hidden="true" class="brand-mark"></span>
        LifeOS
      </RouterLink>
      <button
        class="navigation-toggle"
        type="button"
        aria-controls="main-navigation"
        :aria-expanded="navigationOpen"
        @click="navigationOpen = !navigationOpen"
      >
        主导航
      </button>
      <nav id="main-navigation" aria-label="主导航" :class="{ 'navigation-open': navigationOpen }">
        <RouterLink
          v-for="page in navigation"
          :key="page.name"
          :to="{ name: page.name }"
          class="navigation-link"
          @click="navigationOpen = false"
        >
          {{ page.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="workspace">
      <RouterView />
    </main>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { RouterLink, RouterView } from 'vue-router'
import { navigation } from './router'
import { restoreEventKey } from './settings'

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
      <nav aria-label="主导航">
        <RouterLink
          v-for="page in navigation"
          :key="page.name"
          :to="{ name: page.name }"
          class="navigation-link"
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

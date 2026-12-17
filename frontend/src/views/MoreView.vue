<script setup lang="ts">
import { RouterLink } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import { moreNavigation, morePage } from '../navigation'
</script>

<template>
  <div>
    <header class="page-header">
      <h1>{{ morePage.label }}</h1>
    </header>
    <nav class="more-navigation" aria-label="更多功能">
      <RouterLink v-for="page in moreNavigation" :key="page.name" class="link-action more-link" :to="{ name: page.name }">
        <span v-if="page.emoji" class="more-emoji" aria-hidden="true">{{ page.emoji }}</span>
        <AppIcon v-else :name="page.icon" />
        {{ page.label }}
        <AppIcon class="more-chevron" name="chevronRight" />
      </RouterLink>
    </nav>
  </div>
</template>

<style scoped>
.more-navigation {
  display: grid;
  padding: var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: var(--surface);
}

.more-emoji {
  display: inline-grid;
  place-items: center;
  width: 24px;
  height: 24px;
  line-height: 1;
}

.more-navigation .more-link {
  min-height: var(--touch-target);
  gap: var(--space-3);
  padding-inline: var(--space-3);
  color: var(--ink);
  font-size: var(--subheading-size);
  -webkit-tap-highlight-color: transparent;
}

.more-navigation .more-link:active {
  background: var(--surface-hover);
}

.more-chevron {
  margin-inline-start: auto;
}
</style>

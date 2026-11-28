<script setup lang="ts">
import { RouterLink, useRoute } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'

const route = useRoute()
</script>

<template>
  <header class="page-header">
    <h1>{{ route.meta.label }}</h1>
  </header>
  <section class="panel module-status">
    <p>此页面将在后续阶段开放。</p>
    <RouterLink class="link-action" :to="{ name: 'home' }">返回首页<AppIcon name="chevronRight" /></RouterLink>
  </section>
</template>

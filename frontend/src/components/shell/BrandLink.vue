<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { t } from '@/i18n'
</script>

<template>
  <RouterLink :to="{ name: 'home' }" :aria-label="t('shell.brand')" class="focus-ring flex items-center gap-1 rounded-control text-lead font-semibold tracking-tight">
    <svg viewBox="0 0 24 24" class="size-4" aria-hidden="true">
      <rect width="24" height="24" rx="7.5" class="fill-foreground" />
      <path d="M7.5 12.5l3 3 6-6.5" class="fill-none stroke-background stroke-2" stroke-linecap="round" stroke-linejoin="round" />
    </svg>
    LifeOS
  </RouterLink>
</template>

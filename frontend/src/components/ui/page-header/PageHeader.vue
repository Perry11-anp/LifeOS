<script setup lang="ts">
defineProps<{ title: string }>()
</script>

<template>
  <header class="flex flex-wrap items-end gap-x-3 gap-y-2">
    <div class="min-w-0">
      <p v-if="$slots.eyebrow" class="text-caption text-muted-foreground"><slot name="eyebrow" /></p>
      <h1 class="text-display">{{ title }}</h1>
    </div>
    <div v-if="$slots.default" class="ml-auto flex flex-wrap items-center gap-2 empty:hidden max-md:ml-0 max-md:w-full"><slot /></div>
  </header>
</template>

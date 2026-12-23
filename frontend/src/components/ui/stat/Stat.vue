<script setup lang="ts">
defineProps<{ label: string; value?: string | number; unit?: string; note?: string; empty?: string; large?: boolean }>()
</script>

<!-- One figure with what it means. -->
<template>
  <div class="grid min-w-0 content-start gap-0.5">
    <p class="text-caption text-muted-foreground">{{ label }}</p>
    <p v-if="value !== undefined" class="font-semibold tabular-nums wrap-anywhere" :class="large ? 'text-figure' : 'text-heading'">
      {{ value }}<span v-if="unit" class="ml-0.5 text-body font-normal tracking-normal text-muted-foreground">{{ unit }}</span>
    </p>
    <p v-else class="text-lead text-faint-foreground">{{ empty }}</p>
    <p v-if="note || $slots.default" class="text-caption text-muted-foreground"><slot>{{ note }}</slot></p>
  </div>
</template>

<script setup lang="ts">
defineProps<{ items: readonly { label: string; value?: string | number | null }[] }>()
</script>

<!-- What a record says about itself. Fields without a value are left out. -->
<template>
  <dl v-if="items.some(({ value }) => value || value === 0)" class="grid gap-3 md:grid-cols-2">
    <template v-for="{ label, value } in items" :key="label">
      <div v-if="value || value === 0" class="grid content-start gap-0.5" :class="{ 'md:col-span-2': String(value).length > 40 }">
        <dt class="text-caption text-muted-foreground">{{ label }}</dt>
        <dd class="whitespace-pre-wrap">{{ value }}</dd>
      </div>
    </template>
  </dl>
</template>

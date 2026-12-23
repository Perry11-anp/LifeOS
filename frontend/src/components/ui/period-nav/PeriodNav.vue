<script setup lang="ts">
import { IconButton } from '../button'

defineProps<{ label: string; previousLabel: string; nextLabel: string; previousDisabled?: boolean; nextDisabled?: boolean }>()
const emit = defineEmits<{ previous: []; next: [] }>()
</script>

<!-- One step back or forward in time, and the period itself (the slot) to jump to any other. -->
<template>
  <div class="glass inline-flex h-(--control) items-center rounded-full p-1" role="group" :aria-label="label">
    <IconButton class="aspect-square h-full w-auto" icon="chevronLeft" :label="previousLabel" :disabled="previousDisabled" @click="emit('previous')" />
    <slot />
    <IconButton class="aspect-square h-full w-auto" icon="chevronRight" :label="nextLabel" :disabled="nextDisabled" @click="emit('next')" />
  </div>
</template>

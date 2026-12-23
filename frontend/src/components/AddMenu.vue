<script setup lang="ts">
import { IconButton } from '@/components/ui/button'
import { DropdownMenu } from '@/components/ui/dropdown-menu'
import type { MenuItem } from '@/components/ui/dropdown-menu'

/** Every way to add something to a section. The first is the usual one; when it is the only one, it runs at once and names the button. */
defineProps<{ label: string; items: readonly MenuItem[]; disabled?: boolean }>()
</script>

<template>
  <DropdownMenu v-if="items.length > 1" :items="items"><IconButton icon="plus" :label="label" variant="secondary" :disabled="disabled" /></DropdownMenu>
  <IconButton v-else-if="items[0]" icon="plus" :label="items[0].label" variant="secondary" :disabled="disabled" @click="items[0].run?.($event.currentTarget)" />
</template>

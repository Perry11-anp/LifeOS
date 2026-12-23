<script setup lang="ts">
import { computed } from 'vue'
import { isTouch } from '@/composables/media'
import { IconButton } from '../button'
import { DropdownMenu } from '../dropdown-menu'
import type { MenuItem } from '../dropdown-menu'
import { t } from '@/i18n'

const props = defineProps<{
  /** What the actions belong to, in the name of every button. */
  name: string
  items: readonly MenuItem[]
  disabled?: boolean
  /** In the heading of a record: always there. In a list they wait for the pointer. */
  visible?: boolean
}>()

// With a pointer, up to three actions stand in the row and more go into the menu. A finger gets one button with a menu.
const inline = computed(() => isTouch.value ? [] : props.items.length <= 3 ? props.items : props.items.slice(0, 2))
const rest = computed(() => props.items.slice(inline.value.length))
</script>

<template>
  <div
    v-if="items.length" class="flex items-center transition-opacity duration-(--duration-fast)"
    :class="{ 'not-touch:opacity-0 group-hover/row:opacity-100 focus-within:opacity-100 has-[[aria-expanded=true]]:opacity-100': !visible }"
    role="group" :aria-label="t('row.actions', { name })"
  >
    <IconButton
      v-for="item in inline" :key="item.label" :icon="item.icon!" :label="t('row.action', { action: item.label, name })" :hint="item.label" :disabled="disabled || item.disabled"
      :variant="item.destructive ? 'destructive-ghost' : 'ghost'" :class="item.destructive && 'text-muted-foreground hover:not-disabled:text-destructive'" @click="item.run?.($event.currentTarget)"
    />
    <DropdownMenu v-if="rest.length" :items="rest"><IconButton icon="more" :label="t('row.more', { name })" :hint="t('common.more')" :disabled="disabled" /></DropdownMenu>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRoot, DropdownMenuSeparator, DropdownMenuTrigger,
} from 'reka-ui'
import { RouterLink } from 'vue-router'
import { useOverlay } from '@/composables/overlay'
import { Icon } from '../icon'
import type { MenuItem } from './types'

const props = defineProps<{ items: readonly MenuItem[]; align?: 'start' | 'center' | 'end' }>()
const open = ref(false)
const chosen = ref<MenuItem>()
useOverlay(() => open.value, () => { open.value = false })

// Deleting and the like stands apart, after everything that can be taken back.
const groups = computed(() => [
  props.items.filter((item) => !item.destructive),
  props.items.filter((item) => item.destructive),
].filter((group) => group.length))

// The chosen action starts once the menu is gone and its button has the focus again, so a dialog it opens knows where to
// return to.
function runChosen(event: Event) {
  const item = chosen.value
  chosen.value = undefined
  if (!item?.run) return
  event.preventDefault()
  const button = document.getElementById((event.target as HTMLElement).querySelector('[role="menu"]')?.getAttribute('aria-labelledby') ?? '')
  // The page behind a menu is inert until the menu has left.
  setTimeout(() => {
    if (!button) return
    button.focus()
    item.run?.(button)
  })
}
</script>

<template>
  <DropdownMenuRoot v-model:open="open">
    <DropdownMenuTrigger as-child><slot /></DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent
        :align="align ?? 'end'" :side-offset="6" :collision-padding="12"
        class="frost-popover z-50 min-w-28 max-w-[calc(100vw-24px)] origin-(--reka-dropdown-menu-content-transform-origin) rounded-popover p-1 shadow-popover outline-none data-[state=open]:animate-pop-in"
        :class="{ 'data-[state=closed]:animate-pop-out': !chosen }" @close-auto-focus="runChosen"
      >
        <template v-for="(group, index) in groups" :key="index">
          <DropdownMenuSeparator v-if="index" class="mx-2 my-1 h-px bg-border" />
          <DropdownMenuItem
            v-for="item in group" :key="item.label" :disabled="item.disabled" :as="item.to ? RouterLink : 'div'" :to="item.to"
            class="flex min-h-(--control-sm) cursor-pointer items-center gap-2 rounded-control px-2 py-1 text-body outline-none select-none data-[disabled]:cursor-not-allowed data-[disabled]:text-disabled-foreground"
            :class="item.destructive ? 'text-destructive data-[highlighted]:bg-destructive-soft' : 'data-[highlighted]:bg-accent'"
            @select="chosen = item"
          >
            <Icon v-if="item.icon" :name="item.icon" :class="{ 'text-muted-foreground': !item.destructive && !item.disabled }" />
            <span class="min-w-0 wrap-anywhere">{{ item.label }}</span>
          </DropdownMenuItem>
        </template>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>

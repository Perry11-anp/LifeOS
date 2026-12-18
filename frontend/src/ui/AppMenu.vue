<script setup lang="ts">
import { ref, useId } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import type { IconName } from '../icons'

export interface MenuItem {
  label: string
  run: () => void
  // A defined `checked` makes a checkbox item, or a radio item with `radio`.
  checked?: boolean
  radio?: boolean
  danger?: boolean
}

// A menu button (WAI-ARIA APG): the menu opens in the top layer under its button, arrow keys move between items,
// and Escape, Tab or a click elsewhere closes it and returns focus to the button.
withDefaults(defineProps<{ label: string; items: MenuItem[]; icon?: IconName; text?: string }>(), { icon: 'more' })
const trigger = ref<HTMLButtonElement>()
const menu = ref<HTMLElement>()
const open = ref(false)
const id = useId()

function entries() {
  return [...menu.value?.querySelectorAll<HTMLElement>('[role^="menuitem"]') ?? []]
}

function place() {
  if (!trigger.value || !menu.value) return
  const anchor = trigger.value.getBoundingClientRect()
  const { offsetWidth: width, offsetHeight: height } = menu.value
  const fitsBelow = anchor.bottom + 4 + height <= window.innerHeight - 8 || anchor.top - 4 - height < 8
  menu.value.style.left = `${Math.max(8, Math.min(anchor.right - width, window.innerWidth - width - 8))}px`
  menu.value.style.top = `${fitsBelow ? anchor.bottom + 4 : anchor.top - 4 - height}px`
}

function toggled(event: Event) {
  open.value = (event as ToggleEvent).newState === 'open'
  if (open.value) {
    place()
    entries()[0]?.focus()
  } else if (!document.activeElement || document.activeElement === document.body) {
    trigger.value?.focus({ preventScroll: true })
  }
}

function move(event: KeyboardEvent) {
  const items = entries()
  const index = items.indexOf(document.activeElement as HTMLElement)
  const target = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: items.length - 1 }[event.key]
  if (target !== undefined) {
    event.preventDefault()
    items[(target + items.length) % items.length]?.focus()
  } else if (event.key === 'Tab') {
    menu.value?.hidePopover()
  }
}

function choose(item: MenuItem) {
  menu.value?.hidePopover()
  trigger.value?.focus({ preventScroll: true })
  item.run()
}
</script>

<template>
  <button
    ref="trigger" type="button" :class="text ? 'ghost-button menu-trigger' : 'icon-button'"
    :aria-label="text ? undefined : label" :data-tooltip="text ? undefined : label"
    aria-haspopup="menu" :aria-expanded="open" :aria-controls="id" :popovertarget="id"
  >
    <AppIcon :name="icon" />
    <span v-if="text">{{ text }}</span>
  </button>
  <div :id="id" ref="menu" class="menu" popover role="menu" :aria-label="label" @toggle="toggled" @keydown="move">
    <button
      v-for="item in items" :key="item.label" type="button" tabindex="-1" class="menu-item"
      :class="{ 'menu-item--danger': item.danger }"
      :role="item.checked === undefined ? 'menuitem' : item.radio ? 'menuitemradio' : 'menuitemcheckbox'"
      :aria-checked="item.checked"
      @click="choose(item)"
    >
      <span>{{ item.label }}</span>
      <AppIcon v-if="item.checked" name="check" />
    </button>
  </div>
</template>

<style scoped>
.menu-trigger {
  color: var(--muted);
}

.menu {
  inset: auto;
  min-width: 180px;
  max-width: min(320px, calc(100vw - 16px));
  max-height: min(400px, calc(100dvh - 16px));
  margin: 0;
  padding: var(--space-1);
  overflow: auto;
  overscroll-behavior: contain;
  border: 1px solid transparent;
  border-radius: var(--radius-card);
  background: var(--surface);
  box-shadow: var(--shadow-float);
  color: var(--ink);
  opacity: 1;
  translate: 0 0;
  transition: opacity var(--duration) var(--ease), translate var(--duration) var(--ease);
}

@starting-style {
  .menu:popover-open {
    opacity: 0;
    translate: 0 -4px;
  }
}

.menu-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  width: 100%;
  min-height: 32px;
  padding: 0 var(--space-2);
  border: 0;
  border-radius: var(--radius-control);
  background: transparent;
  color: inherit;
  font-size: var(--text-small);
  text-align: start;
}

.menu-item--danger {
  color: var(--error);
}

.menu-item:focus-visible {
  outline-offset: -2px;
}

@media (hover: hover) {
  .menu-item:hover {
    background: var(--surface-hover);
  }
}

@media (pointer: coarse) {
  .menu-item {
    min-height: var(--touch-target);
  }
}
</style>

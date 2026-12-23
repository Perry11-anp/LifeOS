<script setup lang="ts">
import { ToastAction, ToastClose, ToastRoot, ToastTitle, ToastViewport, useToastManager } from 'reka-ui'
import { t } from '@/i18n'
import { Icon } from '../icon'

const { toasts } = useToastManager()
</script>

<template>
  <ToastRoot
    v-for="toast in toasts" :key="toast.id" :toast="toast"
    class="group pointer-events-auto col-start-1 row-start-1 flex min-h-8 max-w-full items-center gap-2 rounded-full bg-inverse py-1 pr-1 pl-3 text-body text-inverse-foreground shadow-popover data-[state=closed]:animate-toast-out data-[state=open]:animate-toast-in data-[swipe=move]:translate-y-(--reka-toast-swipe-move-y)"
  >
    <Icon :name="toast.status === 'error' ? 'alert' : 'done'" />
    <ToastTitle class="min-w-0 py-0.5 wrap-anywhere" />
    <ToastAction v-if="toast.actionProps" :alt-text="toast.actionProps.altText" class="hit-area flex h-6 shrink-0 items-center gap-1 rounded-full bg-inverse-foreground/15 pr-1 pl-2 font-medium transition-colors hover:bg-inverse-foreground/25" @click="toast.actionProps.onClick?.($event)">
      {{ toast.actionProps.label }}
      <!-- The time left, held while the pointer or the focus is on the toast. -->
      <svg viewBox="0 0 18 18" class="size-3 -rotate-90 fill-none stroke-inverse-foreground stroke-2" aria-hidden="true">
        <circle cx="9" cy="9" r="7" class="opacity-25" />
        <circle cx="9" cy="9" r="7" pathLength="1" stroke-dasharray="1" class="animate-countdown group-hover:paused group-focus-within:paused" />
      </svg>
    </ToastAction>
    <ToastClose v-else :aria-label="t('common.close')" class="hit-area grid size-6 shrink-0 place-items-center rounded-full opacity-60 transition-opacity hover:opacity-100"><Icon name="x" /></ToastClose>
  </ToastRoot>
  <ToastViewport class="pointer-events-none fixed inset-x-3 top-[calc(var(--header-height)+var(--safe-top)+12px)] z-60 mx-auto grid max-w-sm justify-items-center outline-none" />
</template>

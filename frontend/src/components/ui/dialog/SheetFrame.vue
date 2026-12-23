<script setup lang="ts">
import { DrawerContent, DrawerHandle, DrawerOverlay, DrawerPortal, DrawerRoot, DrawerViewport, DrawerVirtualKeyboardProvider } from 'reka-ui'

defineProps<{ open: boolean }>()
const emit = defineEmits<{ requestClose: []; openAutoFocus: [event: Event]; closeAutoFocus: [event: Event] }>()
</script>

<!-- Phones: a sheet from the bottom that can be swiped away. Its last 48px hang below the screen, so pulling it up shows
     more sheet instead of a gap. `clip` and not `hidden`: focusing a field would scroll those 48px into view. -->
<template>
  <DrawerRoot :open="open" @update:open="$event || emit('requestClose')">
    <DrawerVirtualKeyboardProvider>
      <DrawerPortal>
        <DrawerOverlay class="fixed inset-0 z-40 bg-backdrop data-[state=closed]:animate-fade-out data-[state=open]:animate-fade-in" />
        <DrawerViewport class="pointer-events-none fixed inset-0 z-50 flex items-end overflow-clip">
          <DrawerContent
            :aria-describedby="undefined"
            class="frost-popover pointer-events-auto -mb-8 flex max-h-[calc(100dvh-var(--safe-top)+12px)] w-full translate-none transform-[translateY(var(--drawer-swipe-movement-y,0px))] flex-col rounded-t-panel pb-[calc(48px+var(--safe-bottom))] shadow-dialog outline-none transition-transform duration-(--duration-slow) ease-glide data-swiping:duration-0 data-[state=closed]:animate-sheet-out data-[state=open]:animate-sheet-in"
            @open-auto-focus="emit('openAutoFocus', $event)" @close-auto-focus="emit('closeAutoFocus', $event)"
          >
            <DrawerHandle class="mx-auto mt-1 h-1 w-6 shrink-0 rounded-full bg-border-strong" />
            <slot />
          </DrawerContent>
        </DrawerViewport>
      </DrawerPortal>
    </DrawerVirtualKeyboardProvider>
  </DrawerRoot>
</template>

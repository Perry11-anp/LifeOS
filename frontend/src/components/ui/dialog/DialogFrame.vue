<script setup lang="ts">
import { DialogContent, DialogOverlay, DialogPortal, DialogRoot } from 'reka-ui'

defineProps<{ open: boolean }>()
const emit = defineEmits<{ requestClose: []; openAutoFocus: [event: Event]; closeAutoFocus: [event: Event] }>()
</script>

<!-- Desktop and tablet: centred. -->
<template>
  <DialogRoot :open="open" @update:open="$event || emit('requestClose')">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-40 bg-backdrop data-[state=closed]:animate-fade-out data-[state=open]:animate-fade-in" />
      <DialogContent
        :aria-describedby="undefined"
        class="frost-popover fixed inset-0 z-50 m-auto flex h-fit max-h-[calc(100dvh-72px)] w-[min(540px,calc(100vw-72px))] flex-col rounded-panel shadow-dialog outline-none data-[state=closed]:animate-dialog-out data-[state=open]:animate-dialog-in"
        @open-auto-focus="emit('openAutoFocus', $event)" @close-auto-focus="emit('closeAutoFocus', $event)"
      >
        <slot />
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

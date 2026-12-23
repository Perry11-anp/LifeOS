<script setup lang="ts">
import { TooltipContent, TooltipPortal, TooltipRoot, TooltipTrigger } from 'reka-ui'

// Fallthrough attributes (class, data-…, listeners, another trigger's props) belong to the control in the slot.
defineOptions({ inheritAttrs: false })
defineProps<{ text?: string; shortcut?: string; side?: 'top' | 'right' | 'bottom' | 'left'; disabled?: boolean }>()
</script>

<!-- Opens after 500ms, at once when moving on from another tooltip. The timing is set in App.vue. -->
<template>
  <TooltipRoot :disabled="disabled || !text">
    <TooltipTrigger as-child v-bind="$attrs"><slot /></TooltipTrigger>
    <TooltipPortal>
      <TooltipContent
        :side="side" :side-offset="6" :collision-padding="12"
        class="z-60 flex items-center gap-1 rounded-control bg-inverse px-2 py-1 text-micro font-medium text-inverse-foreground shadow-popover data-[state=delayed-open]:animate-fade-in"
      >
        {{ text }}<kbd v-if="shortcut" class="font-sans opacity-60">{{ shortcut }}</kbd>
      </TooltipContent>
    </TooltipPortal>
  </TooltipRoot>
</template>

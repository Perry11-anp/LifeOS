<script setup lang="ts">
import { PopoverAnchor, PopoverContent, PopoverPortal, PopoverRoot, PopoverTrigger } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { useOverlay } from '@/composables/overlay'
import { cn } from '@/lib/utils'

// Fallthrough attributes belong to the panel, not to the trigger.
defineOptions({ inheritAttrs: false })
defineProps<{
  /** Names the popover for assistive technology. */
  label: string
  /** Opens next to this element instead of a trigger in the slot. */
  anchor?: HTMLElement
  side?: 'top' | 'right' | 'bottom' | 'left'
  align?: 'start' | 'center' | 'end'
  class?: HTMLAttributes['class']
}>()
const emit = defineEmits<{ openAutoFocus: [event: Event]; closeAutoFocus: [event: Event] }>()
const open = defineModel<boolean>('open', { default: false })
useOverlay(() => open.value, () => { open.value = false })
</script>

<template>
  <PopoverRoot v-model:open="open">
    <PopoverAnchor v-if="anchor" :reference="anchor" />
    <PopoverTrigger v-else as-child><slot name="trigger" /></PopoverTrigger>
    <PopoverPortal>
      <PopoverContent
        v-bind="$attrs" :side="side" :align="align ?? 'center'" :side-offset="6" :collision-padding="12" :aria-label="label"
        :class="cn('frost-popover z-50 max-h-(--reka-popover-content-available-height) max-w-[calc(100vw-24px)] origin-(--reka-popover-content-transform-origin) overflow-y-auto rounded-popover p-1 text-body shadow-popover outline-none data-[state=closed]:animate-pop-out data-[state=open]:animate-pop-in', $props.class)"
        @open-auto-focus="emit('openAutoFocus', $event)" @close-auto-focus="emit('closeAutoFocus', $event)"
      >
        <slot />
      </PopoverContent>
    </PopoverPortal>
  </PopoverRoot>
</template>

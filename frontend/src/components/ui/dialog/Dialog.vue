<script setup lang="ts">
import { watch } from 'vue'
import { DialogTitle, DrawerTitle } from 'reka-ui'
import { t } from '@/i18n'
import { rememberFocus } from '@/composables/focus'
import { isPhone } from '@/composables/media'
import { useOverlay } from '@/composables/overlay'
import { IconButton } from '../button'
import DialogFrame from './DialogFrame.vue'
import SheetFrame from './SheetFrame.vue'

const props = defineProps<{ open: boolean; title: string }>()
/** Asked by Escape, a click outside, a swipe, the back button and the close button. The parent decides. */
const emit = defineEmits<{ close: [] }>()
useOverlay(() => props.open, () => emit('close'))

let giveBackFocus = rememberFocus()
watch(() => props.open, (open) => { if (open) giveBackFocus = rememberFocus() })

// Start in the field marked `autofocus`, else in the first one. On a phone that would push the keyboard over the sheet,
// so there only a marked field gets the focus.
function takeFocus(event: Event) {
  event.preventDefault()
  const content = event.target as HTMLElement
  const field = content.querySelector<HTMLElement>('[autofocus]')
    ?? (isPhone.value ? null : content.querySelector<HTMLElement>('[data-dialog-body] :is(input:not([tabindex="-1"]), textarea, [role="combobox"]):not(:disabled)'))
  ;(field ?? content).focus()
}
</script>

<!-- One dialog for every screen. The title and the footer stay put, the body scrolls. -->
<template>
  <component :is="isPhone ? SheetFrame : DialogFrame" :open="open" @request-close="emit('close')" @open-auto-focus="takeFocus" @close-auto-focus="giveBackFocus($event)">
    <slot name="frame">
      <header class="flex items-center gap-2 p-(--panel-padding) pb-2">
        <component :is="isPhone ? DrawerTitle : DialogTitle" class="min-w-0 flex-1 text-heading font-semibold">{{ title }}</component>
        <IconButton icon="x" :label="t('common.close')" class="-my-1 -mr-1" @click="emit('close')" />
      </header>
      <div class="min-h-0 overflow-y-auto overscroll-contain px-(--panel-padding) pb-(--panel-padding)" data-dialog-body><slot /></div>
    </slot>
  </component>
</template>

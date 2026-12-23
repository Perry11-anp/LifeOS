<script setup lang="ts">
import { ref, watch } from 'vue'
import {
  AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogOverlay, AlertDialogPortal, AlertDialogRoot, AlertDialogTitle,
} from 'reka-ui'
import { t } from '@/i18n'
import { rememberFocus } from '@/composables/focus'
import { useOverlay } from '@/composables/overlay'
import { Button } from '../button'
import { Popover } from '../popover'
import { isOpen, request, settle } from './confirm'

const busy = ref(false)
const error = ref('')
let giveBackFocus = rememberFocus()

watch(isOpen, (open) => {
  if (!open) return
  giveBackFocus = rememberFocus()
  error.value = ''
})
useOverlay(() => isOpen.value && !request.value?.anchor, cancel)

function cancel() {
  if (!busy.value) settle(false)
}

async function accept() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await request.value?.action?.()
    settle(true)
  } catch (reason) {
    error.value = reason instanceof Error && reason.message ? reason.message : t('common.failed')
  } finally {
    busy.value = false
  }
}
</script>

<!-- Shows the question asked with confirm(). One of these stands in App.vue. The safe answer has the focus. -->
<template>
  <Popover
    v-if="request?.anchor" :open="isOpen" :anchor="request.anchor" :label="request.title" align="end"
    class="w-45 p-3" @update:open="$event || cancel()" @close-auto-focus="giveBackFocus($event)"
  >
    <p class="font-semibold wrap-anywhere">{{ request.title }}</p>
    <p v-if="request.description" class="text-caption text-muted-foreground">{{ request.description }}</p>
    <p v-if="error" class="mt-1 text-caption text-destructive" role="alert">{{ error }}</p>
    <div class="mt-2 flex justify-end gap-1">
      <Button size="sm" variant="ghost" :disabled="busy" @click="cancel">{{ request.cancelLabel ?? t('common.cancel') }}</Button>
      <Button size="sm" :variant="request.destructive ? 'destructive' : 'primary'" :loading="busy" @click="accept">{{ request.confirmLabel }}</Button>
    </div>
  </Popover>
  <AlertDialogRoot v-else :open="isOpen" @update:open="$event || cancel()">
    <AlertDialogPortal>
      <AlertDialogOverlay class="fixed inset-0 z-50 bg-backdrop data-[state=closed]:animate-fade-out data-[state=open]:animate-fade-in" />
      <AlertDialogContent
        v-if="request"
        class="frost-popover fixed inset-0 z-50 m-auto grid h-fit max-h-[calc(100dvh-72px)] w-[min(420px,calc(100vw-36px))] gap-2 overflow-y-auto rounded-panel p-(--panel-padding) text-body shadow-dialog outline-none data-[state=closed]:animate-dialog-out data-[state=open]:animate-dialog-in"
        @close-auto-focus="giveBackFocus($event)"
      >
        <AlertDialogTitle class="text-heading font-semibold">{{ request.title }}</AlertDialogTitle>
        <AlertDialogDescription class="text-muted-foreground">{{ request.description }}</AlertDialogDescription>
        <ul v-if="request.details?.length" class="grid gap-1 rounded-control bg-accent p-2 text-caption">
          <li v-for="detail in request.details" :key="detail" class="wrap-anywhere">{{ detail }}</li>
        </ul>
        <p v-if="error" class="text-destructive" role="alert">{{ error }}</p>
        <div class="mt-2 flex justify-end gap-2 max-md:grid max-md:grid-cols-2">
          <AlertDialogCancel as-child><Button :disabled="busy">{{ request.cancelLabel ?? t('common.cancel') }}</Button></AlertDialogCancel>
          <Button :variant="request.destructive ? 'destructive' : 'primary'" :loading="busy" @click="accept">{{ request.confirmLabel }}</Button>
        </div>
      </AlertDialogContent>
    </AlertDialogPortal>
  </AlertDialogRoot>
</template>

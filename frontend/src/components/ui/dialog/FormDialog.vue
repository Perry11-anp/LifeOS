<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { DialogTitle, DrawerTitle } from 'reka-ui'
import { t } from '@/i18n'
import { isPhone } from '@/composables/media'
import { Button, IconButton } from '../button'
import { confirm } from '../confirm'
import Dialog from './Dialog.vue'

const props = defineProps<{
  open: boolean
  title: string
  submitLabel: string
  submitDisabled?: boolean
  /** What it does cannot be undone. */
  destructive?: boolean
  busy?: boolean
  error?: string
}>()
const emit = defineEmits<{ submit: []; close: [] }>()

const form = ref<HTMLFormElement>()
let openedValues = ''

// What the fields hold, to tell whether anything was changed since the dialog opened. Selects and date pickers keep a
// native field for this and for the browser's own validation. Buttons do not count: a phone that is turned gets others.
function fieldValues() {
  const fields = Array.from(form.value?.elements ?? []).filter((element) => !(element instanceof HTMLButtonElement))
  return JSON.stringify(fields.map((field) => {
    if (field instanceof HTMLInputElement && (field.type === 'checkbox' || field.type === 'radio')) return field.checked
    if (field instanceof HTMLInputElement && field.type === 'file') return field.files?.length ?? 0
    return 'value' in field ? field.value : null
  }))
}

watch(() => props.open, async (open) => {
  if (!open) return
  await nextTick()
  openedValues = props.error ? '' : fieldValues() // It opens again when a save fails, and what it holds is not saved then.
}, { immediate: true, flush: 'post' })

async function requestClose() {
  if (props.busy) return
  if (fieldValues() !== openedValues) {
    const discard = await confirm({
      title: t('form.discardTitle'), description: t('form.discardDescription'),
      confirmLabel: t('form.discard'), cancelLabel: t('form.keepEditing'), destructive: true,
    })
    if (!discard || !props.open) return
  }
  emit('close')
}

function submit() {
  if (!props.busy && !props.submitDisabled) emit('submit')
}
</script>

<!-- A form in a dialog. On a phone 取消 and 保存 sit in the title bar, where the keyboard never covers them. -->
<template>
  <Dialog :open="open" :title="title" @close="requestClose">
    <template #frame>
      <form
        ref="form" class="flex min-h-0 flex-col" @submit.prevent="submit"
        @keydown.ctrl.enter.prevent="form?.requestSubmit()" @keydown.meta.enter.prevent="form?.requestSubmit()"
      >
        <header v-if="isPhone" class="grid grid-cols-[1fr_auto_1fr] items-center gap-1 p-2">
          <Button variant="ghost" class="justify-self-start px-2" :disabled="busy" @click="requestClose">{{ t('common.cancel') }}</Button>
          <DrawerTitle class="min-w-0 text-center text-lead font-semibold">{{ title }}</DrawerTitle>
          <Button type="submit" :variant="destructive ? 'destructive' : 'primary'" class="justify-self-end" :loading="busy" :disabled="submitDisabled" :aria-label="submitLabel">{{ destructive ? submitLabel : t('common.save') }}</Button>
        </header>
        <header v-else class="flex items-center gap-2 p-(--panel-padding) pb-2">
          <DialogTitle class="min-w-0 flex-1 text-heading font-semibold">{{ title }}</DialogTitle>
          <IconButton icon="x" :label="t('common.close')" class="-my-1 -mr-1" :disabled="busy" @click="requestClose" />
        </header>
        <div class="grid min-h-0 gap-3 overflow-y-auto overscroll-contain px-(--panel-padding) pt-1 pb-(--panel-padding)" data-dialog-body>
          <slot />
          <p v-if="error && isPhone" class="text-destructive" role="alert">{{ error }}</p>
        </div>
        <footer v-if="!isPhone" class="flex items-center justify-end gap-2 border-t border-border px-(--panel-padding) py-3">
          <p v-if="error" class="mr-auto min-w-0 text-destructive" role="alert">{{ error }}</p>
          <Button :disabled="busy" @click="requestClose">{{ t('common.cancel') }}</Button>
          <Button type="submit" :variant="destructive ? 'destructive' : 'primary'" :loading="busy" :disabled="submitDisabled">{{ submitLabel }}</Button>
        </footer>
      </form>
    </template>
  </Dialog>
</template>

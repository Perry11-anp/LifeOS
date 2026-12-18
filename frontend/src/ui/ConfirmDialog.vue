<script setup lang="ts">
import { nextTick, ref, useId, watch } from 'vue'
import { confirmation } from './confirm'

const dialog = ref<HTMLDialogElement>()
const pending = ref(false)
const error = ref('')
const titleId = useId()
const descriptionId = useId()

watch(confirmation, async (request) => {
  error.value = ''
  if (!request) return
  await nextTick()
  if (!dialog.value?.open) dialog.value?.showModal()
})

function finish(confirmed: boolean) {
  const request = confirmation.value
  confirmation.value = undefined
  dialog.value?.close()
  request?.settle(confirmed)
}

function cancel() {
  if (!pending.value) finish(false)
}

async function submit() {
  const request = confirmation.value
  if (!request || pending.value) return
  pending.value = true
  error.value = ''
  try {
    await request.run()
    if (confirmation.value === request) finish(true)
  } catch (cause) {
    if (confirmation.value === request) error.value = (cause as Error).message
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <dialog
    v-if="confirmation" ref="dialog" class="confirm-dialog" role="alertdialog"
    :aria-labelledby="titleId" :aria-describedby="descriptionId" @cancel.prevent="cancel"
  >
    <h2 :id="titleId">{{ confirmation.title }}</h2>
    <div :id="descriptionId" class="confirm-details">
      <p v-for="line in confirmation.details" :key="line">{{ line }}</p>
    </div>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <div class="confirm-actions">
      <button class="secondary-button" type="button" autofocus :disabled="pending" @click="cancel">取消</button>
      <button class="confirm-danger" type="button" :disabled="pending" @click="submit">
        {{ pending ? '正在删除…' : confirmation.action }}
      </button>
    </div>
  </dialog>
</template>

<style scoped>
.confirm-dialog[open] {
  display: grid;
  gap: var(--space-3);
}

.confirm-dialog {
  width: min(440px, calc(100% - 32px));
  max-height: calc(100dvh - 32px);
  padding: var(--space-6);
  overflow: auto;
  overscroll-behavior: contain;
  border: 1px solid transparent;
  border-radius: var(--radius-dialog);
  background: var(--surface);
  box-shadow: var(--shadow-float);
  color: var(--ink);
  overflow-wrap: anywhere;
}

.confirm-dialog::backdrop {
  background: var(--modal-backdrop);
}

h2 {
  font-size: var(--heading-size);
}

.confirm-details {
  display: grid;
  gap: var(--space-2);
  color: var(--muted);
}

.confirm-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--space-2);
  margin-top: var(--space-1);
}

.confirm-danger {
  min-height: 32px;
  padding: 0 var(--space-3);
  border: 1px solid transparent;
  border-radius: var(--radius-control);
  background: var(--error-fill);
  color: var(--on-danger);
  font-weight: 500;
}

.confirm-danger:disabled {
  background: var(--disabled-surface);
  color: var(--disabled-ink);
}

@media (hover: hover) {
  .confirm-danger:hover:enabled {
    background: var(--error-fill-hover);
  }
}
</style>

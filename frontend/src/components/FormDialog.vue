<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'
import AppIcon from './AppIcon.vue'

const props = defineProps<{
  open: boolean
  title: string
  submitLabel: string
  submitDisabled?: boolean
  busy?: boolean
  error?: string
}>()
const emit = defineEmits<{ submit: []; close: [] }>()

const dialog = ref<HTMLDialogElement>()
const form = ref<HTMLFormElement>()
const fields = ref<HTMLElement>()
const keepEditingButton = ref<HTMLButtonElement>()
const titleId = useId()
const confirming = ref(false)
let openedValues = ''
let lastField: HTMLElement | null = null
let pressedOutside = false

// What the fields hold, to tell whether anything was changed since the dialog opened.
function fieldValues() {
  return JSON.stringify(Array.from(form.value?.elements ?? [], (field) => {
    if (field instanceof HTMLInputElement && (field.type === 'checkbox' || field.type === 'radio')) return field.checked
    if (field instanceof HTMLInputElement && field.type === 'file') return field.files?.length ?? 0
    return 'value' in field ? field.value : null
  }))
}

// A form names the field to start in with `autofocus` when the first one already holds the usual value.
function firstField() {
  return fields.value?.querySelector<HTMLElement>(':is(input, select, textarea)[autofocus]:not(:disabled)')
    ?? fields.value?.querySelector<HTMLElement>(':is(input, select, textarea):not(:disabled)')
}

watch(() => props.open, async (open) => {
  confirming.value = false
  if (!open) {
    // Closing hands focus back to the button that opened the dialog.
    dialog.value?.close()
    return
  }
  await nextTick()
  if (!props.open || !dialog.value || dialog.value.open) return
  dialog.value.showModal()
  lastField = firstField() ?? null
  lastField?.focus()
  openedValues = fieldValues()
}, { immediate: true })

// A form that is removed while open (its parent stops showing it) still hands focus back.
onBeforeUnmount(() => dialog.value?.close())

function requestClose() {
  if (props.busy) return
  if (!confirming.value && fieldValues() !== openedValues) {
    confirming.value = true
    void nextTick(() => keepEditingButton.value?.focus())
    return
  }
  emit('close')
}

function keepEditing() {
  confirming.value = false
  lastField?.focus()
}

function rememberField(event: FocusEvent) {
  lastField = event.target as HTMLElement
}

function cancelled(event: Event) {
  // Chrome lets a second Escape close the dialog without asking; `closed` keeps the page in step.
  if (!event.cancelable) return
  event.preventDefault()
  requestClose()
}

function closed() {
  if (props.open) emit('close')
}

// A click counts as outside only when it starts and ends on the backdrop, so a text selection
// dragged past the edge does not close the form.
function outside(event: MouseEvent) {
  if (!dialog.value || event.target !== dialog.value) return false
  const box = dialog.value.getBoundingClientRect()
  return event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom
}

function pressed(event: PointerEvent) {
  pressedOutside = outside(event)
}

function clicked(event: MouseEvent) {
  if (pressedOutside && outside(event)) requestClose()
  pressedOutside = false
}

function submit() {
  if (props.busy || props.submitDisabled) return
  confirming.value = false
  emit('submit')
}
</script>

<template>
  <Teleport to="body">
    <dialog
      v-if="open" ref="dialog" class="form-dialog" :aria-labelledby="titleId"
      @cancel="cancelled" @close="closed" @pointerdown="pressed" @click="clicked"
    >
      <form
        ref="form" class="form-dialog-form"
        @submit.prevent="submit" @keydown.ctrl.enter.prevent="form?.requestSubmit()" @keydown.meta.enter.prevent="form?.requestSubmit()"
      >
        <h2 :id="titleId" class="form-dialog-title">{{ title }}</h2>
        <button
          type="button" class="icon-button form-dialog-close" aria-label="关闭" data-tooltip="关闭"
          :disabled="busy" @click="requestClose"
        ><AppIcon name="x" /></button>
        <div ref="fields" class="planning-form form-dialog-fields" @focusin="rememberField" @input="confirming = false">
          <slot />
        </div>
        <div v-if="error || confirming" class="form-dialog-note">
          <p v-if="error" class="error-message" role="alert">{{ error }}</p>
          <div v-if="confirming" class="form-dialog-confirm">
            <p role="alert">放弃未保存的内容？</p>
            <div class="planning-actions">
              <button ref="keepEditingButton" type="button" class="secondary-button" @click="keepEditing">继续编辑</button>
              <button type="button" class="danger-button" @click="emit('close')">放弃</button>
            </div>
          </div>
        </div>
        <div class="form-dialog-actions">
          <button type="button" class="secondary-button form-dialog-cancel" :disabled="busy" @click="requestClose">取消</button>
          <button type="submit" class="primary-button form-dialog-submit" :aria-label="submitLabel" :disabled="busy || submitDisabled">
            <span class="form-dialog-label">{{ submitLabel }}</span>
            <span class="form-dialog-label-short">保存</span>
          </button>
        </div>
      </form>
    </dialog>
  </Teleport>
</template>

<style scoped>
/* Desktop: a centred glass dialog. The fields scroll; the title and the buttons stay put. */
.form-dialog {
  width: min(560px, calc(100% - var(--space-8)));
  max-height: calc(100dvh - 2 * var(--space-8));
  padding: 0;
  overflow: visible;
  border: 1px solid var(--line);
  border-radius: var(--radius-2xl);
  color: var(--ink);
  background-color: var(--surface);
  box-shadow: var(--shadow-float);
  overflow-wrap: anywhere;
}

.form-dialog[open] {
  display: flex;
  flex-direction: column;
  animation: form-dialog-enter var(--duration) var(--ease);
}

.form-dialog::backdrop {
  background: var(--modal-backdrop);
  animation: form-dialog-fade var(--duration) var(--ease);
}

@supports (backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px)) {
  .form-dialog {
    background-color: var(--dialog-glass);
    -webkit-backdrop-filter: var(--frost);
    backdrop-filter: var(--frost);
  }
}

.form-dialog-form {
  display: grid;
  flex: 1 1 auto;
  min-height: 0;
  grid-template-columns: minmax(0, 1fr) auto;
  grid-template-rows: auto minmax(0, 1fr) auto auto;
  grid-template-areas:
    "title close"
    "fields fields"
    "note note"
    "actions actions";
  align-items: center;
  padding-top: var(--space-5);
}

.form-dialog-title {
  grid-area: title;
  margin: 0 0 0 var(--space-6);
  font-size: var(--heading-size);
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.35;
}

.form-dialog-close {
  grid-area: close;
  margin-inline: var(--space-2) var(--space-4);
}

.form-dialog-fields {
  grid-area: fields;
  grid-template-columns: minmax(0, 1fr);
  align-self: stretch;
  margin-top: 0;
  padding: var(--space-4) var(--space-6) var(--space-1);
  overflow-y: auto;
  overscroll-behavior: contain;
}

.form-dialog-note {
  grid-area: note;
  display: grid;
  gap: var(--space-3);
  padding: var(--space-4) var(--space-6) 0;
}

.form-dialog-confirm {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2) var(--space-3);
  padding: var(--space-2) var(--space-2) var(--space-2) var(--space-4);
  border-radius: var(--radius-lg);
  background: var(--surface-hover);
  font-size: var(--text-small);
}

.form-dialog-confirm .planning-actions {
  gap: var(--space-2);
}

.form-dialog-confirm button {
  min-height: 32px;
}

.form-dialog-actions {
  grid-area: actions;
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
  padding: var(--space-6);
}

.form-dialog-label-short {
  display: none;
}

/* Phones: a sheet that rises from the bottom, with 取消 and 保存 at the top where the keyboard cannot cover them. */
@media (width < 768px) {
  .form-dialog {
    inset: auto 0 0;
    width: 100%;
    max-width: 100%;
    max-height: calc(100dvh - var(--safe-area-top) - var(--space-6));
    margin: 0;
    border: 0;
    border-radius: var(--radius-2xl) var(--radius-2xl) 0 0;
    box-shadow: var(--glass-rim), var(--shadow-float);
  }

  .form-dialog[open] {
    animation-name: form-dialog-rise;
  }

  .form-dialog-form {
    grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
    grid-template-rows: auto auto minmax(0, 1fr);
    grid-template-areas:
      "cancel title submit"
      "note note note"
      "fields fields fields";
    column-gap: var(--space-2);
    padding-top: var(--space-3);
  }

  .form-dialog-title {
    margin: 0;
    font-size: var(--subheading-size);
    font-weight: 600;
    letter-spacing: 0;
    text-align: center;
  }

  .form-dialog-close {
    display: none;
  }

  .form-dialog-actions {
    display: contents;
  }

  .form-dialog-actions > button {
    min-height: var(--touch-target);
  }

  .form-dialog-cancel {
    grid-area: cancel;
    justify-self: start;
    margin-inline-start: max(var(--space-4), var(--safe-area-left));
  }

  .form-dialog-submit {
    grid-area: submit;
    justify-self: end;
    margin-inline-end: max(var(--space-4), var(--safe-area-right));
  }

  .form-dialog-label {
    display: none;
  }

  .form-dialog-label-short {
    display: inline;
  }

  .form-dialog-fields {
    padding: var(--space-4) max(var(--space-5), var(--safe-area-right)) calc(var(--space-6) + var(--safe-area-bottom))
      max(var(--space-5), var(--safe-area-left));
  }

  .form-dialog-note {
    padding: var(--space-3) var(--space-5) 0;
  }

  .form-dialog-confirm button {
    min-height: var(--touch-target);
  }
}

@keyframes form-dialog-enter {
  from {
    opacity: 0;
    transform: translateY(8px) scale(0.98);
  }
}

@keyframes form-dialog-rise {
  from {
    transform: translateY(100%);
  }
}

@keyframes form-dialog-fade {
  from {
    opacity: 0;
  }
}
</style>

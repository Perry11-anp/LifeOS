<script setup lang="ts">
import { computed, nextTick, ref, useId, watch } from 'vue'
import { request } from '../api'

type CommonProps = { label: string; name?: string; details?: string; disabled?: boolean }
const props = defineProps<CommonProps & { resource?: string; id?: number; remove?: () => Promise<unknown> }>()
const emit = defineEmits<{ deleted: [] }>()
const open = ref(false)
const pending = ref(false)
const error = ref('')
const dialog = ref<HTMLDialogElement>()
const titleId = useId()
const descriptionId = useId()
const recordKey = computed(() => JSON.stringify([props.resource, props.id, props.name]))

function close() {
  dialog.value?.close()
  open.value = false
  error.value = ''
}

watch(recordKey, close)

async function ask() {
  open.value = true
  await nextTick()
  dialog.value?.showModal()
}

function cancel() {
  if (!pending.value) close()
}

async function submit() {
  if (pending.value || props.disabled) return
  const record = recordKey.value
  pending.value = true
  error.value = ''
  try {
    if (props.remove) {
      await props.remove()
    } else {
      await request(`/api/${props.resource}/${props.id}`, '删除失败，请重试。', { method: 'DELETE' }, true)
    }
    if (record === recordKey.value) {
      close()
      emit('deleted')
    }
  } catch (cause) {
    if (record === recordKey.value) error.value = (cause as Error).message
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <div class="record-delete">
    <button class="danger-button" type="button" :disabled="disabled || pending" @click="ask">{{ label }}</button>
    <Teleport to="body">
      <dialog
        v-if="open" ref="dialog" class="record-delete-dialog" role="alertdialog"
        :aria-labelledby="titleId" :aria-describedby="descriptionId" @cancel.prevent="cancel"
      >
        <div class="record-delete-content">
          <h2 :id="titleId">确认删除</h2>
          <div :id="descriptionId" class="record-delete-description">
            <p>{{ name ? '确定删除「' + name + '」？' : '确定' + label + '？' }}此操作无法撤销。</p>
            <p v-if="details">{{ details }}</p>
          </div>
          <p v-if="error" class="error-message" role="alert">{{ error }}</p>
          <div class="planning-actions">
            <button class="secondary-button" type="button" autofocus :disabled="pending" @click="cancel">取消删除</button>
            <button class="danger-button" type="button" :disabled="pending || disabled" @click="submit">
              {{ pending ? '正在删除…' : '确认删除' }}
            </button>
          </div>
        </div>
      </dialog>
    </Teleport>
  </div>
</template>

<style scoped>
.record-delete-dialog {
  position: fixed;
  inset: 0;
  margin: auto;
  width: min(440px, calc(100% - 32px));
  max-height: calc(100dvh - 32px);
  padding: 22px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 12px;
  color: inherit;
  background: var(--surface);
  box-shadow: 0 18px 64px #202b2340;
  overflow-wrap: anywhere;
}

.record-delete-dialog::backdrop {
  background: #202b2370;
}

.record-delete-content,
.record-delete-description {
  display: grid;
  gap: 10px;
}

.record-delete-content > h2 {
  font-size: 1.2rem;
}

.record-delete-content .planning-actions {
  justify-content: flex-end;
}
</style>

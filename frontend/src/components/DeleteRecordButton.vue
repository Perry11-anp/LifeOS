<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { request } from '../api'

type CommonProps = { label: string; name?: string; details?: string; disabled?: boolean }
const props = defineProps<CommonProps & { resource?: string; id?: number; remove?: () => Promise<unknown> }>()
const emit = defineEmits<{ deleted: [] }>()
const open = ref(false)
const pending = ref(false)
const error = ref('')
const cancelButton = ref<HTMLButtonElement>()
const openButton = ref<HTMLButtonElement>()
const recordKey = computed(() => JSON.stringify([props.resource, props.id, props.name]))

watch(recordKey, () => {
  open.value = false
  error.value = ''
})

async function ask() {
  open.value = true
  await nextTick()
  cancelButton.value?.focus()
}

async function cancel() {
  open.value = false
  error.value = ''
  await nextTick()
  openButton.value?.focus()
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
      open.value = false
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
    <button v-if="!open" ref="openButton" class="danger-button" type="button" :disabled="disabled || pending" @click="ask">{{ label }}</button>
    <div v-else class="record-delete-confirmation" role="group" :aria-label="name ? '确认删除：' + name : label">
      <p>{{ name ? '确定删除「' + name + '」？' : '确定' + label + '？' }}此操作无法撤销。</p>
      <p v-if="details">{{ details }}</p>
      <div class="planning-actions">
        <button ref="cancelButton" class="secondary-button" type="button" :disabled="pending" @click="cancel">取消删除</button>
        <button class="danger-button" type="button" :disabled="pending || disabled" @click="submit">确认删除</button>
      </div>
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    </div>
  </div>
</template>

<style scoped>
.record-delete-confirmation {
  display: grid;
  gap: 8px;
  max-width: 32rem;
  padding: 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--surface);
  overflow-wrap: anywhere;
}
</style>

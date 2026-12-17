<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { lifeosFetch } from '../transport'

const props = defineProps<{ attachmentId: number; name: string }>()
const container = ref<HTMLElement>()
const viewer = ref<HTMLDialogElement>()
const source = ref('')
const failed = ref(false)
const controller = new AbortController()
let observer: IntersectionObserver | undefined

async function readImage() {
  observer?.disconnect()
  failed.value = false
  try {
    const response = await lifeosFetch(`/api/attachments/${props.attachmentId}`, { signal: controller.signal })
    if (!response.ok) throw new Error('无法加载作品图片。')
    const image = await response.blob()
    if (!controller.signal.aborted) source.value = URL.createObjectURL(image)
  } catch {
    if (!controller.signal.aborted) failed.value = true
  }
}

onMounted(() => {
  if (!container.value || typeof IntersectionObserver === 'undefined') {
    void readImage()
    return
  }
  observer = new IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) void readImage()
  })
  observer.observe(container.value)
})

onUnmounted(() => {
  controller.abort()
  observer?.disconnect()
  if (source.value) URL.revokeObjectURL(source.value)
})
</script>

<template>
  <div ref="container" class="cloud-work-image">
    <button v-if="source" class="image-button" type="button" @click="viewer?.showModal()">
      <img :src="source" :alt="name" />
    </button>
    <button v-else-if="failed" class="secondary-button" type="button" @click="readImage">重新加载图片</button>
    <dialog v-if="source" ref="viewer" class="image-viewer" :aria-label="name">
      <button autofocus class="secondary-button" type="button" @click="viewer?.close()">关闭图片</button>
      <img :src="source" :alt="name" />
    </dialog>
  </div>
</template>

<style scoped>
.cloud-work-image { min-height: 1px; margin-top: var(--space-3); }
.image-button { display: block; padding: 0; border: 0; background: transparent; cursor: zoom-in; }
.image-button img { display: block; max-width: 100%; max-height: 330px; border-radius: var(--radius-control); }
.image-viewer { max-width: calc(100% - 24px); max-height: calc(100% - 24px); }
.image-viewer img { display: block; max-width: 100%; max-height: 75vh; margin-top: var(--space-3); }
.image-viewer::backdrop { background: var(--modal-backdrop); }
</style>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { t } from '@/i18n'
import { cloudMode, lifeosFetch } from '@/transport'

const props = defineProps<{ attachmentId: number; name: string }>()
const path = computed(() => `/api/attachments/${props.attachmentId}`)
const container = ref<HTMLElement>()
// In the cloud a picture may arrive in parts, so it is fetched when it comes into view and shown from memory.
const source = ref(cloudMode ? '' : path.value)
const failed = ref(false)
const open = ref(false)
const controller = new AbortController()
let observer: IntersectionObserver | undefined

async function read() {
  observer?.disconnect()
  failed.value = false
  try {
    const response = await lifeosFetch(path.value, { signal: controller.signal })
    if (!response.ok) throw new Error()
    const image = await response.blob()
    if (!controller.signal.aborted) source.value = URL.createObjectURL(image)
  } catch {
    if (!controller.signal.aborted) failed.value = true
  }
}

onMounted(() => {
  if (!cloudMode || !container.value) return
  observer = new IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) void read()
  })
  observer.observe(container.value)
})
onUnmounted(() => {
  controller.abort()
  observer?.disconnect()
  if (source.value.startsWith('blob:')) URL.revokeObjectURL(source.value)
})
</script>

<!-- The picture of a work; a tap shows it large. -->
<template>
  <div ref="container" class="mt-1 min-h-px">
    <button v-if="source" type="button" class="focus-ring block cursor-zoom-in overflow-hidden rounded-control" :aria-label="t('hobbies.viewImage', { name })" @click="open = true">
      <img :src="source" :alt="name" loading="lazy" class="max-h-50 max-w-full" />
    </button>
    <Button v-else-if="failed" size="sm" icon="repeat" @click="read">{{ t('hobbies.reloadImage') }}</Button>
    <Dialog :open="open" :title="name" @close="open = false"><img :src="source" :alt="name" class="mx-auto max-h-[72dvh] max-w-full rounded-control" /></Dialog>
  </div>
</template>

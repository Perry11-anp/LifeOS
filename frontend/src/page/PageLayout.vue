<script setup lang="ts">
import { defineAsyncComponent, ref, toRef, watch } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import EmojiPicker from '../ui/EmojiPicker.vue'
import { imageAddress, uploadPageImage, usePage } from './pages'
import type { PageSummary } from './pages'

// The editor and its dependencies load only when a page body is shown.
const RichText = defineAsyncComponent(() => import('./RichText.vue'))

/** A module or record page: optional cover, icon, title, properties, free body, then the page's blocks.
 * A module page passes its fixed `icon`; a record page's icon is its own and can be changed. A draft record
 * (no key yet) shows only its title until it is created. */
const props = defineProps<{ pageKey: string | null; title: string; icon?: string; wide?: boolean }>()
const emit = defineEmits<{ meta: [summary: PageSummary] }>()
const { page, error, change, queueBody, reload } = usePage(toRef(props, 'pageKey'))
const coverAddress = ref('')
const coverInput = ref<HTMLInputElement>()
const actionError = ref('')

watch(() => page.value?.coverId, async (id) => {
  coverAddress.value = ''
  if (!id) return
  try {
    const address = await imageAddress(`/api/attachments/${id}`)
    if (page.value?.coverId === id) coverAddress.value = address
  } catch {
    actionError.value = '封面加载失败，请刷新页面后重试。'
  }
}, { immediate: true })

async function act(work: () => Promise<unknown>) {
  actionError.value = ''
  try {
    await work()
    if (page.value) emit('meta', { icon: page.value.icon, coverId: page.value.coverId })
  } catch (cause) {
    actionError.value = (cause as Error).message
  }
}

function uploadCover(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (file && page.value) {
    const key = page.value.key
    void act(async () => change({ coverId: (await uploadPageImage(key, file)).id }))
  }
}
</script>

<template>
  <article class="page" :class="{ 'page--wide': wide }">
    <div v-if="coverAddress" class="page-cover">
      <img :src="coverAddress" alt="" />
      <div class="page-cover-actions">
        <button class="page-chip" type="button" @click="coverInput?.click()">更换封面</button>
        <button class="page-chip" type="button" @click="act(() => change({ coverId: null }))">移除封面</button>
      </div>
    </div>
    <div class="page-frame">
      <header class="page-head" :class="{ 'page-head--cover': coverAddress }">
        <span v-if="icon" class="page-icon" aria-hidden="true">{{ icon }}</span>
        <EmojiPicker
          v-else-if="page?.icon" label="更换图标" :current="page.icon"
          @pick="(emoji) => act(() => change({ icon: emoji }))"
        ><span class="page-icon">{{ page.icon }}</span></EmojiPicker>
        <div v-if="page && (!icon && !page.icon || !page.coverId)" class="page-head-actions">
          <EmojiPicker v-if="!icon && !page.icon" label="添加图标" @pick="(emoji) => act(() => change({ icon: emoji }))">
            <span class="page-chip"><AppIcon name="smile" />添加图标</span>
          </EmojiPicker>
          <button v-if="!page.coverId" class="page-chip" type="button" @click="coverInput?.click()">
            <AppIcon name="image" />添加封面
          </button>
        </div>
        <slot name="title"><h1 class="page-title">{{ title }}</h1></slot>
        <p v-if="actionError" class="error-message" role="alert">{{ actionError }}</p>
      </header>
      <slot name="properties" />
      <div v-if="pageKey" class="page-body">
        <RichText v-if="page" :key="page.key" :page-key="page.key" :content="page.body" :label="`${title}的正文`" @change="queueBody" />
        <div v-else-if="error" class="load-error">
          <p class="error-message" role="alert">{{ error }}</p>
          <button type="button" class="secondary-button" @click="reload">重新加载</button>
        </div>
      </div>
      <slot />
    </div>
    <input
      ref="coverInput" class="sr-only" type="file" tabindex="-1" aria-hidden="true"
      accept="image/png,image/jpeg,image/webp" @change="uploadCover"
    />
  </article>
</template>

<style scoped>
.page {
  --page-measure: 720px;
  padding-bottom: var(--space-12);
}

.page-cover {
  position: relative;
  height: clamp(120px, 30vh, 280px);
}

.page-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.page-cover-actions {
  position: absolute;
  inset-inline-end: var(--page-padding);
  bottom: var(--space-3);
  display: flex;
  gap: var(--space-1);
  opacity: 0;
  transition: opacity var(--duration-fast) var(--ease);
}

.page-cover:focus-within .page-cover-actions {
  opacity: 1;
}

.page-cover-actions .page-chip {
  background: var(--surface);
  box-shadow: var(--shadow-float);
}

.page-frame {
  width: 100%;
  max-width: calc(var(--page-measure) + 2 * var(--page-padding));
  margin-inline: auto;
  padding-inline: var(--page-padding);
}

.page--wide .page-frame {
  max-width: calc(var(--content-width) + 2 * var(--page-padding));
}

.page-head {
  position: relative;
  padding-top: var(--space-12);
}

.page-head--cover {
  padding-top: 0;
}

.page-head-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
  margin-bottom: var(--space-2);
  margin-inline-start: calc(var(--space-2) * -1);
  opacity: 0;
  transition: opacity var(--duration-fast) var(--ease);
}

/* Only focus on the chips themselves reveals them: the title takes focus on every page load. */
.page-head-actions:focus-within {
  opacity: 1;
}

@media (hover: hover) {
  .page-cover:hover .page-cover-actions,
  .page-head:hover .page-head-actions {
    opacity: 1;
  }
}

@media (hover: none) {
  .page-cover-actions,
  .page-head-actions {
    opacity: 1;
  }
}

.page-chip {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  min-height: 28px;
  padding: 0 var(--space-2);
  border: 1px solid transparent;
  border-radius: var(--radius-control);
  background: transparent;
  color: var(--muted);
  font-size: var(--text-small);
  white-space: nowrap;
}

@media (hover: hover) {
  .page-chip:hover {
    background: var(--surface-hover);
    color: var(--ink);
  }
}

@media (pointer: coarse) {
  .page-chip {
    min-height: var(--touch-target);
  }
}

.page-icon {
  display: block;
  width: fit-content;
  margin-bottom: var(--space-2);
  font-size: 4.5rem;
  line-height: 1.1;
}

.page-head--cover .page-icon {
  margin-top: -2.4rem;
}

.page-head--cover .page-head-actions {
  padding-top: var(--space-4);
}

:deep(.page-title),
:deep(.page-title-input) {
  font-size: var(--text-title);
  font-weight: 700;
  line-height: 1.2;
  overflow-wrap: anywhere;
}

.page-head .error-message {
  margin-top: var(--space-2);
}

.page-body {
  max-width: var(--page-measure);
  margin-top: var(--space-6);
}
</style>

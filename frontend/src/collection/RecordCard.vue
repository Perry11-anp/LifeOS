<script setup lang="ts">
import { computed, ref, watchEffect } from 'vue'
import AppMenu from '../ui/AppMenu.vue'
import { imageAddress } from '../page/pages'
import { hasValue, recordMenu } from './collection'
import type { CollectionStore, Field, Row } from './collection'
import FieldValue from './FieldValue.vue'
import RecordLink from './RecordLink.vue'

// A gallery or board card. The title link covers the whole card; the menu sits above it.
const props = defineProps<{ store: CollectionStore; row: Row; fields: Field[]; preview?: boolean }>()
const page = computed(() => props.store.pages.value[props.row.id])
const cover = ref('')
const shown = computed(() => props.fields.filter((field) => hasValue(field, props.row)))

watchEffect(async () => {
  const id = page.value?.coverId
  cover.value = ''
  if (props.preview && id) cover.value = await imageAddress(`/api/attachments/${id}`).catch(() => '')
})
</script>

<template>
  <li class="record-card">
    <div v-if="preview" class="record-card-preview" aria-hidden="true">
      <img v-if="cover" :src="cover" alt="" />
      <span v-else-if="page?.icon">{{ page.icon }}</span>
    </div>
    <div class="record-card-body">
      <RecordLink :store="store" :row="row" />
      <span v-for="field in shown" :key="field.key" class="record-card-field">
        <span class="sr-only">{{ field.label }}：</span><FieldValue :field="field" :row="row" />
      </span>
    </div>
    <div class="record-card-menu">
      <AppMenu :label="`「${row.title}」的更多操作`" :items="recordMenu(store, row)" />
    </div>
  </li>
</template>

<style scoped>
.record-card {
  position: relative;
  display: flex;
  flex-direction: column;
  min-width: 0;
  overflow: hidden;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-card);
  background: var(--surface);
  transition: background-color var(--duration-fast) var(--ease);
}

.record-card:has(.record-link:focus-visible) {
  outline: 2px solid var(--focus);
  outline-offset: 2px;
}

.record-card :deep(.record-link) {
  outline: none;
}

.record-card :deep(.record-link)::after {
  content: "";
  position: absolute;
  inset: 0;
}

@media (hover: hover) {
  .record-card:hover {
    background: var(--surface-hover);
  }
}

.record-card-preview {
  display: grid;
  place-items: center;
  height: 140px;
  border-bottom: 1px solid var(--line);
  background: var(--surface-subtle);
  font-size: 3rem;
}

.record-card-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.record-card-body {
  display: grid;
  gap: var(--space-1);
  padding: var(--space-3);
  padding-inline-end: var(--space-10);
}

.record-card-field {
  color: var(--muted);
}

.record-card-menu {
  position: absolute;
  z-index: 1;
  top: var(--space-1);
  inset-inline-end: var(--space-1);
  border-radius: var(--radius-control);
  background: var(--surface);
  opacity: 0;
}

.record-card:focus-within .record-card-menu,
.record-card-menu:has([aria-expanded="true"]) {
  opacity: 1;
}

@media (hover: hover) {
  .record-card:hover .record-card-menu {
    opacity: 1;
  }
}

@media (hover: none) {
  .record-card-menu {
    opacity: 1;
  }
}
</style>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { recordRoute } from './collection'
import type { CollectionStore, Row } from './collection'

// The record's own page is the link target, so it opens in a new tab and works on phones. On wider screens a plain
// click opens it beside the database instead (DESIGN.md §2).
const props = defineProps<{ store: CollectionStore; row: Row }>()
const router = useRouter()
const route = useRoute()
const key = computed(() => `${props.store.collection.name}:${props.row.id}`)
const href = computed(() => router.resolve(recordRoute(props.store.collection, props.row.id, route.query)).href)
const icon = computed(() => props.store.pages.value[props.row.id]?.icon)

function open(event: MouseEvent) {
  if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  if (!window.matchMedia('(min-width: 768px)').matches) return
  event.preventDefault()
  void router.push({ query: { ...route.query, peek: key.value } })
}
</script>

<template>
  <a class="record-link" :href="href" :data-record="key" @click="open">
    <span v-if="icon" class="record-link-icon" aria-hidden="true">{{ icon }}</span>
    <span class="record-link-title">{{ row.title }}</span>
  </a>
</template>

<style scoped>
.record-link {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
  color: var(--ink);
  font-weight: 500;
  text-decoration: none;
  overflow-wrap: anywhere;
}

.record-link-icon {
  flex: none;
}

@media (hover: hover) {
  .record-link:hover .record-link-title {
    text-decoration: underline;
    text-decoration-color: var(--line-strong);
    text-underline-offset: 3px;
  }
}
</style>

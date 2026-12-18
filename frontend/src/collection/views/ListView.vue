<script setup lang="ts">
import AppMenu from '../../ui/AppMenu.vue'
import { hasValue, recordMenu } from '../collection'
import type { CollectionStore, Field, Row } from '../collection'
import FieldValue from '../FieldValue.vue'
import RecordLink from '../RecordLink.vue'

defineProps<{ store: CollectionStore; rows: Row[]; fields: Field[] }>()
</script>

<template>
  <ul class="record-list">
    <li v-for="row in rows" :key="row.id" class="record-list-row">
      <RecordLink :store="store" :row="row" />
      <span class="record-list-fields">
        <template v-for="field in fields" :key="field.key">
          <span v-if="hasValue(field, row)"><span class="sr-only">{{ field.label }}：</span><FieldValue :field="field" :row="row" /></span>
        </template>
      </span>
      <span class="record-list-menu">
        <AppMenu :label="`「${row.title}」的更多操作`" :items="recordMenu(store, row)" />
      </span>
    </li>
  </ul>
</template>

<style scoped>
.record-list {
  margin-top: var(--space-2);
  padding: 0;
  list-style: none;
}

.record-list-row {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1) var(--space-4);
  min-height: 40px;
  padding: 6px 40px 6px var(--space-2);
  border-bottom: 1px solid var(--line);
}

.record-list-row > :first-child {
  flex: 1 1 12rem;
}

.record-list-fields {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1) var(--space-3);
  color: var(--muted);
  font-size: var(--text-small);
}

.record-list-menu {
  position: absolute;
  top: var(--space-1);
  inset-inline-end: var(--space-1);
  opacity: 0;
}

.record-list-row:focus-within .record-list-menu,
.record-list-menu:has([aria-expanded="true"]) {
  opacity: 1;
}

@media (hover: hover) {
  .record-list-row:hover {
    background: var(--surface-hover);
  }

  .record-list-row:hover .record-list-menu {
    opacity: 1;
  }
}

@media (hover: none) {
  .record-list-menu {
    opacity: 1;
  }
}
</style>

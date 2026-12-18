<script setup lang="ts">
import { computed } from 'vue'
import AppMenu from '../../ui/AppMenu.vue'
import { recordMenu } from '../collection'
import type { CollectionStore, Field, Row } from '../collection'
import FieldValue from '../FieldValue.vue'
import RecordLink from '../RecordLink.vue'

const props = defineProps<{ store: CollectionStore; rows: Row[]; fields: Field[] }>()
const titleLabel = computed(() => props.store.collection.fields.find((field) => field.key === 'title')?.label)
</script>

<template>
  <div class="table-scroll">
    <table class="record-table">
      <thead>
        <tr>
          <th scope="col">{{ titleLabel }}</th>
          <th v-for="field in fields" :key="field.key" scope="col">{{ field.label }}</th>
          <th scope="col" class="record-table-actions"><span class="sr-only">操作</span></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.id">
          <th scope="row"><RecordLink :store="store" :row="row" /></th>
          <td v-for="field in fields" :key="field.key"><FieldValue :field="field" :row="row" /></td>
          <td class="record-table-actions">
            <AppMenu :label="`「${row.title}」的更多操作`" :items="recordMenu(store, row)" />
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.table-scroll {
  position: relative;
  overflow-x: auto;
}

.record-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-small);
}

th,
td {
  min-width: 140px;
  padding: 6px var(--space-2);
  border-bottom: 1px solid var(--line);
  text-align: start;
  vertical-align: top;
}

:is(th, td) + :is(th, td):not(.record-table-actions) {
  border-inline-start: 1px solid var(--line);
}

thead th {
  color: var(--muted);
  font-weight: 400;
  white-space: nowrap;
}

tbody th {
  min-width: 220px;
  font-weight: 500;
}

.record-table-actions {
  width: 40px;
  min-width: 40px;
  padding-block: 2px;
}

tbody .record-table-actions {
  opacity: 0;
}

tr:focus-within .record-table-actions,
.record-table-actions:has([aria-expanded="true"]) {
  opacity: 1;
}

@media (hover: hover) {
  tbody tr:hover {
    background: var(--surface-hover);
  }

  tr:hover .record-table-actions {
    opacity: 1;
  }
}

@media (hover: none) {
  tbody .record-table-actions {
    opacity: 1;
  }
}
</style>

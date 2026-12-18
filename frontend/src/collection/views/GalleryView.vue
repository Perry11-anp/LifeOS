<script setup lang="ts">
import { computed } from 'vue'
import type { CollectionStore, Field, Row } from '../collection'
import RecordCard from '../RecordCard.vue'

const props = defineProps<{ store: CollectionStore; rows: Row[]; fields: Field[] }>()
// Cards get a preview area once any record has a cover, so a gallery without covers stays compact.
const preview = computed(() => props.rows.some((row) => props.store.pages.value[row.id]?.coverId))
</script>

<template>
  <ul class="gallery">
    <RecordCard v-for="row in rows" :key="row.id" :store="store" :row="row" :fields="fields" :preview="preview" />
  </ul>
</template>

<style scoped>
.gallery {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(240px, 100%), 1fr));
  gap: var(--space-4);
  padding: 0;
  margin-top: var(--space-4);
  list-style: none;
}
</style>

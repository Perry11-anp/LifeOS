<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import type { CollectionStore } from '../collection/collection'
import CollectionView from '../collection/CollectionView.vue'
import { navigation } from '../navigation'
import PageLayout from './PageLayout.vue'
import RecordPage from './RecordPage.vue'
import RecordPeek from './RecordPeek.vue'

/** A module's page: its body and database, or one of its records as a full page (`/dreams/12`, `/dreams/new`). A
 * record opened from the database on a wide screen shows in the peek instead (`?peek=dreams:12`). */
const props = defineProps<{ store: CollectionStore }>()
const route = useRoute()
const { collection } = props.store
const module = navigation.find((page) => page.name === collection.module)
const recordId = (value: string) => value === 'new' ? null : Number(value)
const record = computed(() => typeof route.params.id === 'string' && route.params.id ? recordId(route.params.id) : undefined)
const peek = computed(() => {
  const [name, id = ''] = String(route.query.peek ?? '').split(':')
  return name === collection.name && /^([1-9]\d*|new)$/.test(id) ? recordId(id) : undefined
})

onMounted(() => void props.store.load())
// A record opened by its address may be newer than the loaded list, such as one added in another tab.
watch([record, peek], ([page, side]) => {
  const id = page ?? side
  const { loaded, loading, rows } = props.store
  if (id && loaded.value && !loading.value && !rows.value.some((row) => row.id === id)) void props.store.load()
})
</script>

<template>
  <RecordPage v-if="record !== undefined" :store="store" :id="record" />
  <template v-else>
    <PageLayout :page-key="collection.module" :title="module?.label ?? collection.label" :icon="module?.emoji" wide>
      <CollectionView :store="store" />
    </PageLayout>
    <RecordPeek v-if="peek !== undefined" :store="store" :id="peek" />
  </template>
</template>

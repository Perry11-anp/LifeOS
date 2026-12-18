<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import type { CollectionStore } from '../collection/collection'
import CollectionView from '../collection/CollectionView.vue'
import { navigation } from '../navigation'
import PageLayout from './PageLayout.vue'
import RecordPage from './RecordPage.vue'
import RecordPeek from './RecordPeek.vue'

/** A module's page: its body and databases, or one of their records as a full page (`/dreams/12`, `/dreams/new`,
 * `/annual-plan/month-goals/5`). A record opened from a database on a wide screen shows in the peek instead
 * (`?peek=dreams:12`). Content of the module's own, such as the plan year, goes above the databases. */
const props = defineProps<{ stores: CollectionStore[] }>()
const route = useRoute()
const { collection } = props.stores[0]
const module = navigation.find((page) => page.name === collection.module)
const recordId = (value: string) => value === 'new' ? null : Number(value)
const storeOf = (name: unknown) => props.stores.find((store) => store.collection.path === (name || undefined))
const record = computed(() => {
  const { id, collection: name } = route.params
  const store = storeOf(name)
  return typeof id === 'string' && id && store ? { store, id: recordId(id) } : undefined
})
const peek = computed(() => {
  const [name, id = ''] = String(route.query.peek ?? '').split(':')
  const store = props.stores.find((item) => item.collection.name === name)
  return store && /^([1-9]\d*|new)$/.test(id) ? { store, id: recordId(id) } : undefined
})

onMounted(() => props.stores.forEach((store) => void store.load()))
// A record opened by its address may be newer than the loaded list, such as one added in another tab.
watch(() => record.value ?? peek.value, (shown) => {
  if (!shown?.id) return
  const { loaded, loading, rows } = shown.store
  if (loaded.value && !loading.value && !rows.value.some((row) => row.id === shown.id)) void shown.store.load()
})
</script>

<template>
  <RecordPage v-if="record" :key="record.store.collection.name" :store="record.store" :id="record.id" />
  <template v-else>
    <PageLayout :page-key="collection.module" :title="module?.label ?? collection.label" :icon="module?.emoji" wide>
      <slot />
      <CollectionView v-for="store in stores" :key="store.collection.name" :store="store" />
    </PageLayout>
    <RecordPeek v-if="peek" :key="peek.store.collection.name" :store="peek.store" :id="peek.id" />
  </template>
</template>

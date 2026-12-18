<script setup lang="ts">
import { computed, nextTick, ref, useId } from 'vue'
import type { Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import type { IconName } from '../icons'
import AppMenu from '../ui/AppMenu.vue'
import type { MenuItem } from '../ui/AppMenu.vue'
import { fieldValue, recordRoute, sortRows, viewLabels } from './collection'
import type { CollectionStore, ViewType } from './collection'
import BoardView from './views/BoardView.vue'
import GalleryView from './views/GalleryView.vue'
import ListView from './views/ListView.vue'
import TableView from './views/TableView.vue'

/** A database on a page (DESIGN.md §2): view tabs, then search, sort, shown properties and the one filled action,
 * creating a record. The view, sort and hidden properties are remembered per database; the search is not. */
const props = defineProps<{ store: CollectionStore }>()
const { collection, rows, view, loaded, loading, error } = props.store
const router = useRouter()
const route = useRoute()
const headingId = useId()
const viewComponents: Record<ViewType, Component> = { table: TableView, board: BoardView, gallery: GalleryView, list: ListView }
const viewIcons: Record<ViewType, IconName> = { table: 'table', board: 'board', gallery: 'gallery', list: 'list' }
const searchButton = ref<HTMLButtonElement>()
const searchInput = ref<HTMLInputElement>()
const searching = ref(false)
const query = ref('')
const words = computed(() => query.value.trim().toLowerCase())

const fields = computed(() => collection.fields.filter((field) => field.key !== 'title' && !view.value.hidden.includes(field.key)))
const shown = computed(() => {
  const textFields = collection.fields.filter((field) => field.type === 'text' || field.type === 'longText')
  const found = words.value
    ? rows.value.filter((row) => textFields.some((field) => String(fieldValue(field, row) ?? '').toLowerCase().includes(words.value)))
    : rows.value
  const sortField = collection.fields.find((field) => field.key === view.value.sort?.field)
  return sortField ? sortRows(found, sortField, view.value.sort?.descending ?? false) : found
})

const sortItems = computed<MenuItem[]>(() => [
  { label: '默认顺序', radio: true, checked: !view.value.sort, run: () => props.store.setView({ sort: null }) },
  ...collection.fields.filter((field) => field.type !== 'longText' && field.type !== 'links').flatMap((field) => [false, true].map((descending) => ({
    label: `${field.label}：${field.type === 'date' ? descending ? '从晚到早' : '从早到晚' : descending ? '降序' : '升序'}`,
    radio: true,
    checked: view.value.sort?.field === field.key && view.value.sort.descending === descending,
    run: () => props.store.setView({ sort: { field: field.key, descending } }),
  }))),
])

const fieldItems = computed<MenuItem[]>(() => collection.fields.filter((field) => field.key !== 'title').map((field) => {
  const hidden = view.value.hidden.includes(field.key)
  return {
    label: field.label,
    checked: !hidden,
    run: () => props.store.setView({
      hidden: hidden ? view.value.hidden.filter((key) => key !== field.key) : [...view.value.hidden, field.key],
    }),
  }
}))

// Wide screens open the new record beside the database; phones open its page.
function create() {
  void router.push(window.matchMedia('(min-width: 768px)').matches
    ? { query: { ...route.query, peek: `${collection.name}:new` } }
    : recordRoute(collection, 'new', route.query))
}

async function openSearch() {
  searching.value = true
  await nextTick()
  searchInput.value?.focus()
}

// Escape clears the search, then closes it.
async function closeSearch() {
  if (query.value) {
    query.value = ''
    return
  }
  searching.value = false
  await nextTick()
  searchButton.value?.focus()
}
</script>

<template>
  <section class="collection" :aria-labelledby="headingId">
    <h2 :id="headingId" class="collection-title">{{ collection.label }}</h2>
    <div class="collection-bar">
      <div class="collection-views" role="group" aria-label="视图">
        <button
          v-for="type in collection.views" :key="type" type="button" class="view-tab"
          :aria-pressed="view.type === type" @click="store.setView({ type })"
        ><AppIcon :name="viewIcons[type]" />{{ viewLabels[type] }}</button>
      </div>
      <div class="collection-tools">
        <label v-if="searching || query" class="collection-search">
          <AppIcon name="search" />
          <input
            ref="searchInput" v-model="query" type="search" placeholder="搜索" :aria-label="`搜索${collection.label}`"
            @keydown.esc.prevent.stop="closeSearch" @blur="searching = false"
          />
        </label>
        <button
          v-else ref="searchButton" class="icon-button" type="button" :aria-label="`搜索${collection.label}`"
          data-tooltip="搜索" @click="openSearch"
        ><AppIcon name="search" /></button>
        <AppMenu label="排序" icon="sort" :items="sortItems" />
        <AppMenu label="显示的属性" icon="eye" :items="fieldItems" />
        <button class="primary-button" type="button" @click="create"><AppIcon name="plus" />新建{{ collection.noun }}</button>
      </div>
    </div>

    <p v-if="loading && !loaded" class="collection-note" role="status">正在读取{{ collection.label }}…</p>
    <div v-if="error" class="load-error">
      <p class="error-message" role="alert">{{ error }}</p>
      <button type="button" class="secondary-button" @click="store.load">重新加载</button>
    </div>
    <template v-if="loaded">
      <div v-if="!rows.length" class="collection-note">
        <p>还没有{{ collection.noun }}。</p>
        <button type="button" class="secondary-button" @click="create"><AppIcon name="plus" />新建{{ collection.noun }}</button>
      </div>
      <div v-else-if="!shown.length" class="collection-note">
        <p>没有找到包含「{{ query.trim() }}」的{{ collection.noun }}。</p>
        <button type="button" class="secondary-button" @click="query = ''">清除搜索</button>
      </div>
      <component :is="viewComponents[view.type]" v-else :store="store" :rows="shown" :fields="fields" />
    </template>
    <p class="sr-only" role="status">{{ words && shown.length ? `找到 ${shown.length} 个${collection.noun}。` : '' }}</p>
  </section>
</template>

<style scoped>
.collection {
  margin-top: var(--space-10);
}

.collection-title {
  margin-bottom: var(--space-2);
  font-size: var(--heading-size);
  font-weight: 600;
}

.collection-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--space-2);
  border-bottom: 1px solid var(--line);
}

.collection-views {
  display: flex;
  gap: var(--space-1);
  min-width: 0;
  overflow-x: auto;
}

.view-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 36px;
  padding: 0 var(--space-2);
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--muted);
  font-size: var(--text-small);
  white-space: nowrap;
  transition: color var(--duration-fast) var(--ease);
}

.view-tab[aria-pressed="true"] {
  border-bottom-color: var(--ink);
  color: var(--ink);
  font-weight: 500;
}

@media (hover: hover) {
  .view-tab:hover {
    color: var(--ink);
  }
}

.collection-tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1);
  margin-inline-start: auto;
  padding-bottom: var(--space-1);
}

.collection-search {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  padding-inline: var(--space-2);
  border-radius: var(--radius-control);
  background: var(--surface-subtle);
  color: var(--muted);
}

.collection-search input {
  width: 10rem;
  padding: 0;
  border: 0;
  background: transparent;
}

.collection-search:focus-within {
  outline: 2px solid var(--focus);
  outline-offset: 0;
}

.collection-search input:focus-visible {
  outline: none;
}

.collection-note {
  display: grid;
  justify-items: start;
  gap: var(--space-3);
  padding: var(--space-6) 0;
  color: var(--muted);
}

.collection .load-error {
  margin-top: var(--space-4);
}

@media (pointer: coarse) {
  .view-tab {
    min-height: var(--touch-target);
  }
}
</style>

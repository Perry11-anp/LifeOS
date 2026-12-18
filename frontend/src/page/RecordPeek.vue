<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import { deleteRecord, recordRoute } from '../collection/collection'
import type { CollectionStore } from '../collection/collection'
import AppMenu from '../ui/AppMenu.vue'
import RecordPage from './RecordPage.vue'

/** A record opened beside its database (DESIGN.md §2): a modal panel from the right, kept in the address so the
 * browser's back button closes it too. Escape, the close button or a click outside closes it, and focus returns to
 * the record in the database, or to its neighbour once it is deleted. */
const props = defineProps<{ store: CollectionStore; id: number | null }>()
const route = useRoute()
const router = useRouter()
const { collection } = props.store
const dialog = ref<HTMLDialogElement>()
const path = route.path
const key = computed(() => `${collection.name}:${props.id ?? 'new'}`)
const row = computed(() => props.store.rows.value.find((item) => item.id === props.id))
const leaving = ref(false)
let neighbour: HTMLElement | undefined
let pressedOutside = false
let unmounting = false

function close() {
  const { peek: _peek, ...query } = route.query
  if (window.history.state?.back === router.resolve({ query }).fullPath) router.back()
  else void router.replace({ query })
}

function remove() {
  const links = [...document.querySelectorAll<HTMLElement>(`[data-record^="${collection.name}:"]`)]
  const index = links.findIndex((link) => link.dataset.record === key.value)
  neighbour = links[index + 1] ?? links[index - 1]
  if (row.value) void deleteRecord(props.store, row.value, () => {
    leaving.value = true
    close()
  })
}

const menu = computed(() => row.value ? [{ label: `删除${collection.noun}`, danger: true, run: remove }] : [])

// The browser can also close the dialog itself, such as on a repeated Escape; the address then follows.
function closed() {
  if (!unmounting) close()
}

function press(event: PointerEvent) {
  pressedOutside = event.target === dialog.value
}

function clickOutside(event: MouseEvent) {
  if (pressedOutside && event.target === dialog.value) close()
}

onMounted(() => dialog.value?.showModal())
// The page behind a modal dialog cannot take focus, so the dialog closes before focus returns.
onBeforeUnmount(() => {
  unmounting = true
  dialog.value?.close()
  if (route.path !== path) return
  const target = document.querySelector<HTMLElement>(`[data-record="${key.value}"]`) ?? neighbour
  target?.focus()
})
</script>

<template>
  <dialog
    ref="dialog" class="peek" :aria-label="row?.title || `新${collection.noun}`"
    @cancel.prevent="close" @close="closed" @pointerdown="press" @click="clickOutside"
  >
    <div class="peek-bar">
      <button class="icon-button" type="button" aria-label="关闭预览" data-tooltip="关闭预览" @click="close">
        <AppIcon name="x" />
      </button>
      <RouterLink v-if="row" class="ghost-button" :to="recordRoute(collection, row.id, route.query)">
        <AppIcon name="expand" />以整页打开
      </RouterLink>
      <span class="peek-menu"><AppMenu v-if="row" label="更多操作" :items="menu" /></span>
    </div>
    <RecordPage v-if="!leaving" :store="store" :id="id" peek />
  </dialog>
</template>

<style scoped>
.peek {
  --page-padding: var(--space-12);
  inset: 0 0 0 auto;
  width: min(760px, calc(100% - var(--space-12)));
  max-width: none;
  height: 100%;
  max-height: none;
  margin: 0;
  padding: 0;
  overflow: auto;
  overscroll-behavior: contain;
  border: 1px solid transparent;
  border-inline-start-color: var(--line);
  background: var(--canvas);
  box-shadow: var(--shadow-float);
  color: var(--ink);
  transition: translate var(--duration-panel) var(--ease);
}

@starting-style {
  .peek[open] {
    translate: 100% 0;
  }
}

.peek::backdrop {
  background: transparent;
}

.peek-bar {
  position: sticky;
  z-index: 2;
  top: 0;
  display: flex;
  align-items: center;
  gap: var(--space-1);
  padding: var(--space-2) var(--space-3);
  background: var(--canvas);
}

.peek-menu {
  margin-inline-start: auto;
}

.peek :deep(.page-head:not(.page-head--cover)) {
  padding-top: var(--space-4);
}

@media (max-width: 767px) {
  .peek {
    --page-padding: var(--space-4);
    width: 100%;
  }
}
</style>

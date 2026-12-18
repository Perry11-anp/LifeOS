<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, useId, watchEffect } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { deleteRecord, isEditable } from '../collection/collection'
import type { CollectionStore, Row } from '../collection/collection'
import FieldValue from '../collection/FieldValue.vue'
import AppMenu from '../ui/AppMenu.vue'
import InlineText from '../ui/InlineText.vue'
import PageLayout from './PageLayout.vue'
import { pageState } from './pages'

/** A record as a page (DESIGN.md §2): its title and properties edited in place, then its own body. A draft (`id`
 * null) becomes a record once its title is entered. Shown as a full page or inside the peek. */
const props = defineProps<{ store: CollectionStore; id: number | null; peek?: boolean }>()
const router = useRouter()
const route = useRoute()
const uid = useId()
const { collection, pages, loaded, loading, error } = props.store
const row = computed(() => props.store.rows.value.find((item) => item.id === props.id) as Row | undefined)
const values = computed(() => row.value as unknown as Record<string, string | null>)
const fields = collection.fields.filter((field) => field.key !== 'title')
const errors = reactive<Record<string, string>>({})
const heading = ref<HTMLElement>()
const leaving = ref(false)
let creating = false

async function save(key: string, value: string | null) {
  errors[key] = ''
  try {
    if (row.value) return await props.store.update(row.value.id, { [key]: value })
    if (key !== 'title' || !value || creating) return
    creating = true
    const { id } = await props.store.create(value).catch((cause: unknown) => {
      creating = false
      throw cause
    })
    await router.replace(props.peek
      ? { query: { ...route.query, peek: `${collection.name}:${id}` } }
      : { name: collection.module, params: { id } })
  } catch (cause) {
    errors[key] = (cause as Error).message
  }
}

const menu = computed(() => row.value ? [{
  label: `删除${collection.noun}`,
  danger: true,
  run: () => void deleteRecord(props.store, row.value!, () => {
    leaving.value = true
    void router.replace({ name: collection.module })
  }),
}] : [])

// A full page names the record in the breadcrumb and the window title.
watchEffect(() => {
  if (props.peek) return
  const title = row.value?.title ?? (props.id === null ? `新${collection.noun}` : undefined)
  pageState.trail = title ? { icon: pages.value[props.id ?? 0]?.icon ?? '', title } : null
  if (title) document.title = `${title} · LifeOS`
})

onMounted(() => {
  if (props.id === null && !props.peek) heading.value?.querySelector('textarea')?.focus()
})
onBeforeUnmount(() => {
  if (!props.peek) pageState.trail = null
})
</script>

<template>
  <div v-if="!row && id !== null && !leaving" class="record-note">
    <p v-if="loading || (!loaded && !error)" role="status">正在读取{{ collection.noun }}…</p>
    <template v-else-if="error">
      <p class="error-message" role="alert">{{ error }}</p>
      <button type="button" class="secondary-button" @click="store.load">重新加载</button>
    </template>
    <template v-else>
      <h1>找不到这个{{ collection.noun }}</h1>
      <p>它可能已被删除。</p>
      <RouterLink class="secondary-button" :to="{ name: collection.module }">查看全部{{ collection.noun }}</RouterLink>
    </template>
  </div>
  <PageLayout
    v-else-if="!leaving" :page-key="row ? `${collection.name}:${row.id}` : null" :title="row?.title || `新${collection.noun}`"
    @meta="(summary) => { if (row) pages[row.id] = summary }"
  >
    <template #title>
      <h1 ref="heading" class="page-title" :aria-label="row?.title">
        <InlineText
          :id="`${uid}-title`" class="page-title-input" kind="text" :value="row?.title ?? ''" required maxlength="200"
          placeholder="无标题" :aria-label="`${collection.noun}名称`" :autofocus="id === null"
          @commit="(value) => save('title', value)"
        />
      </h1>
      <p v-if="errors.title" class="error-message" role="alert">{{ errors.title }}</p>
      <p v-else-if="!row" class="record-hint">输入名称后按 Enter 创建{{ collection.noun }}。</p>
    </template>
    <template #properties>
      <dl v-if="row" class="properties">
        <div v-for="field in fields" :key="field.key" class="property">
          <dt>
            <label v-if="isEditable(field) && !field.editor" :for="`${uid}-${field.key}`">{{ field.label }}</label>
            <template v-else>{{ field.label }}</template>
          </dt>
          <dd>
            <component :is="field.editor" v-if="field.editor" :store="store" :row="row" />
            <InlineText
              v-else-if="isEditable(field)" :id="`${uid}-${field.key}`" :kind="field.type" :value="values[field.key] ?? null"
              :maxlength="field.type === 'longText' ? 2000 : 200" placeholder="未填写" @commit="(value) => save(field.key, value)"
            />
            <span v-else class="property-value"><FieldValue :field="field" :row="row" /></span>
            <p v-if="errors[field.key]" class="error-message" role="alert">{{ errors[field.key] }}</p>
          </dd>
        </div>
      </dl>
    </template>
  </PageLayout>
  <Teleport v-if="!peek && row" defer to="#page-actions">
    <AppMenu label="更多操作" :items="menu" />
  </Teleport>
</template>

<style scoped>
.record-note {
  display: grid;
  justify-items: start;
  gap: var(--space-3);
  max-width: 720px;
  margin-inline: auto;
  color: var(--muted);
}

.record-note h1 {
  color: var(--ink);
  font-size: var(--text-h1);
}

.page-title-input {
  margin-inline-start: -6px;
  padding: 0 6px;
  font-weight: 700;
}

.record-hint {
  margin-top: var(--space-2);
  color: var(--muted);
  font-size: var(--text-small);
}

.properties {
  display: grid;
  gap: 2px;
  margin-top: var(--space-4);
  padding-bottom: var(--space-4);
  border-bottom: 1px solid var(--line);
}

.property {
  display: grid;
  grid-template-columns: clamp(6rem, 30%, 10rem) minmax(0, 1fr);
  gap: var(--space-2);
  align-items: start;
}

.property dt {
  padding-block: 5px;
  color: var(--muted);
  font-size: var(--text-small);
  overflow-wrap: anywhere;
}

.property dd {
  min-width: 0;
}

.property-value {
  display: block;
  padding: 5px var(--space-2);
  font-size: var(--text-small);
}

.property .error-message {
  padding-inline: var(--space-2);
}
</style>

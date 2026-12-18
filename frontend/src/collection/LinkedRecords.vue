<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import type { Choice, Field, Row } from './collection'

// Records pointing at this one, such as a dream's annual goals: each opens its page and can be unlinked, and one of
// the field's choices can be linked.
const props = defineProps<{ row: Row; field: Field }>()
const linked = computed(() => props.field.value!(props.row) as Choice[])
const others = computed(() => props.field.choices?.(props.row) ?? [])
const choice = ref('')
const busy = ref(false)
const error = ref('')

async function link(id: Choice['value'] | undefined, row: Row | null) {
  if (id === undefined || busy.value) return
  busy.value = true
  error.value = ''
  try {
    await props.field.link!(id, row)
    choice.value = ''
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="property-editor">
    <ul v-if="linked.length" class="property-list">
      <li v-for="item in linked" :key="item.value">
        <RouterLink class="property-item" :to="item.to!">{{ item.label }} <span class="property-meta">{{ item.detail }}</span></RouterLink>
        <button
          class="icon-button" type="button" :disabled="busy" :aria-label="`解除关联：${item.label}`" data-tooltip="解除关联"
          @click="link(item.value, null)"
        ><AppIcon name="linkOff" /></button>
      </li>
    </ul>
    <p v-else class="property-meta">还没有关联{{ field.label }}。</p>
    <form
      v-if="others.length" class="property-form"
      @submit.prevent="link(others.find((item) => String(item.value) === choice)?.value, row)"
    >
      <select v-model="choice" :disabled="busy" required :aria-label="`已有${field.label}`">
        <option value="" disabled>选择要关联的{{ field.label }}</option>
        <option v-for="item in others" :key="item.value" :value="String(item.value)">{{ item.label }}</option>
      </select>
      <button type="submit" class="secondary-button" :disabled="busy">关联已有{{ field.label }}</button>
    </form>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.property-list a {
  display: block;
  color: var(--ink);
  font-weight: 500;
  text-decoration: none;
}

@media (hover: hover) {
  .property-list a:hover {
    text-decoration: underline;
    text-decoration-color: var(--line-strong);
    text-underline-offset: 3px;
  }
}
</style>

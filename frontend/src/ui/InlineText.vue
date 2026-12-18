<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { vAutosize } from './autosize'

/** A value edited where it is shown (DESIGN.md §2). Enter or leaving the field saves it, and so does closing the
 * page around it. Escape puts the saved value back; a second Escape reaches the dialog or page around the field.
 * Short text wraps but saves on Enter; long text keeps its line breaks. A required value left empty is restored. */
const props = defineProps<{ value: string | number | null; kind: 'text' | 'longText' | 'date' | 'number'; required?: boolean }>()
const emit = defineEmits<{ commit: [value: string | number | null] }>()
const draft = ref('')
const saved = () => String(props.value ?? '')
watch(saved, (value) => { draft.value = value }, { immediate: true })

// Text left empty is empty text; a date or number left empty is none.
function commit() {
  const text = String(draft.value).trim()
  const next = props.kind === 'text' || props.kind === 'longText' ? text : text ? props.kind === 'number' ? Number(text) : text : null
  if (props.required && !next) draft.value = saved()
  else if (String(next ?? '') !== saved()) emit('commit', next)
}

function keydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && props.kind !== 'longText' && !event.isComposing) {
    event.preventDefault()
    commit()
  } else if (event.key === 'Escape' && String(draft.value) !== saved()) {
    event.preventDefault()
    event.stopPropagation()
    draft.value = saved()
  }
}

onBeforeUnmount(commit)
</script>

<template>
  <input
    v-if="kind === 'date' || kind === 'number'" v-model="draft" class="inline-text" :type="kind"
    :min="kind === 'number' ? 0 : undefined" :max="kind === 'date' ? '9999-12-31' : undefined"
    @blur="commit" @keydown="keydown"
  />
  <textarea v-else v-model="draft" v-autosize class="inline-text" rows="1" @blur="commit" @keydown="keydown"></textarea>
</template>

<style scoped>
.inline-text {
  border-color: transparent;
  background-color: transparent;
  line-height: 1.5;
}

textarea.inline-text {
  display: block;
  width: 100%;
  overflow: hidden;
  resize: none;
  field-sizing: content;
  overflow-wrap: anywhere;
}

.inline-text:focus {
  background-color: var(--surface);
}

@media (hover: hover) {
  .inline-text:hover:not(:focus) {
    background-color: var(--surface-hover);
  }
}
</style>

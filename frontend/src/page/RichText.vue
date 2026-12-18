<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, useId, watch } from 'vue'
import { Editor } from '@tiptap/core'
import type { JSONContent, Range } from '@tiptap/core'
import { blockChoices, editorExtensions, slashKey } from './editor'
import type { BlockChoice } from './editor'
import { uploadPageImage } from './pages'

const props = defineProps<{ pageKey: string; content: JSONContent | null; label: string }>()
const emit = defineEmits<{ change: [body: JSONContent | null] }>()
const host = ref<HTMLElement>()
const menu = ref<HTMLElement>()
const fileInput = ref<HTMLInputElement>()
const editor = shallowRef<Editor>()
const slash = reactive({ active: false, from: 0, query: '', index: 0 })
const uploading = ref(0)
const error = ref('')
const menuId = useId()
const imageTypes = ['image/png', 'image/jpeg', 'image/webp']

const imageChoice: BlockChoice = {
  label: '图片', hint: 'PNG、JPEG 或 WebP，最大 8 MB', keywords: 'image picture photo tp tupian',
  run: (target, range) => {
    target.chain().focus().deleteRange(range).run()
    fileInput.value?.click()
  },
}
const choices = computed(() => {
  const query = slash.query.toLowerCase()
  return [...blockChoices, imageChoice].filter(({ label, keywords }) => label.includes(query) || keywords.includes(query))
})

function choose(choice: BlockChoice) {
  const current = editor.value
  if (!current) return
  const range: Range = { from: slash.from, to: current.state.selection.from }
  choice.run(current, range)
}

function closeSlash() {
  editor.value?.view.dispatch(editor.value.state.tr.setMeta('closeSlash', true))
}

// While the menu is open the editor keeps focus; arrow keys move the highlighted choice, Enter inserts it.
function handleSlashKey(event: KeyboardEvent) {
  const count = choices.value.length
  if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && count) {
    slash.index = (slash.index + (event.key === 'ArrowDown' ? 1 : count - 1)) % count
    return true
  }
  if (event.key === 'Enter' && choices.value[slash.index]) {
    choose(choices.value[slash.index])
    return true
  }
  if (event.key === 'Escape') {
    closeSlash()
    return true
  }
  return false
}

function syncSlash() {
  const state = editor.value && slashKey.getState(editor.value.state)
  if (!state) return
  if (state.query !== slash.query || state.active !== slash.active) slash.index = 0
  Object.assign(slash, { active: state.active, from: state.from, query: state.query })
}

async function insertImages(files: File[], position?: number) {
  error.value = ''
  for (const file of files) {
    uploading.value++
    try {
      const { src } = await uploadPageImage(props.pageKey, file)
      const chain = editor.value?.chain().focus()
      if (position !== undefined) chain?.setTextSelection(position)
      chain?.setImage({ src }).run()
    } catch (cause) {
      error.value = (cause as Error).message
    } finally {
      uploading.value--
    }
  }
}

function takeImages(files: FileList | null | undefined, position?: number) {
  const images = [...files ?? []].filter((file) => imageTypes.includes(file.type))
  if (images.length) void insertImages(images, position)
  return images.length > 0
}

function pickImages(event: Event) {
  const input = event.target as HTMLInputElement
  if (!takeImages(input.files) && input.files?.length) error.value = '请选择 PNG、JPEG 或 WebP 图片。'
  input.value = ''
}

onMounted(() => {
  editor.value = new Editor({
    element: host.value,
    extensions: editorExtensions(handleSlashKey),
    content: props.content ?? '',
    injectCSS: false,
    editorProps: {
      attributes: { class: 'rich-text', role: 'textbox', 'aria-multiline': 'true', 'aria-label': props.label },
      handlePaste: (_, event) => takeImages(event.clipboardData?.files),
      handleDrop: (view, event) => takeImages(event.dataTransfer?.files,
        view.posAtCoords({ left: event.clientX, top: event.clientY })?.pos),
      // Escape leaves the body, so a keyboard user is never held inside it; a second Escape reaches the page.
      handleKeyDown: (view, event) => {
        if (event.key !== 'Escape' || slash.active) return false
        view.dom.blur()
        return true
      },
    },
    onUpdate: ({ editor: current }) => emit('change', current.isEmpty ? null : current.getJSON()),
    onTransaction: syncSlash,
  })
})

onBeforeUnmount(() => editor.value?.destroy())

// The menu lives in the top layer, so a scrolling panel or a transformed dialog never clips or shifts it.
watch(() => slash.active && choices.value.length > 0, async (open) => {
  await nextTick()
  const panel = menu.value
  const current = editor.value
  if (!panel || !current) return
  if (!open) {
    if (panel.matches(':popover-open')) panel.hidePopover()
    return
  }
  panel.showPopover()
  const caret = current.view.coordsAtPos(slash.from)
  const fitsBelow = caret.bottom + 4 + panel.offsetHeight <= window.innerHeight - 8
  panel.style.left = `${Math.max(8, Math.min(caret.left, window.innerWidth - panel.offsetWidth - 8))}px`
  panel.style.top = `${fitsBelow ? caret.bottom + 4 : Math.max(8, caret.top - 4 - panel.offsetHeight)}px`
})

watch(() => [slash.active, slash.index, choices.value.length], () => {
  const dom = editor.value?.view.dom
  if (!dom) return
  if (slash.active && choices.value.length) dom.setAttribute('aria-activedescendant', `${menuId}-${slash.index}`)
  else dom.removeAttribute('aria-activedescendant')
  menu.value?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' })
}, { flush: 'post' })
</script>

<template>
  <div class="rich-text-host">
    <div ref="host"></div>
    <div ref="menu" :id="menuId" class="slash-menu" popover="manual" role="listbox" aria-label="插入内容">
      <div
        v-for="(choice, index) in choices" :id="`${menuId}-${index}`" :key="choice.label" role="option"
        class="slash-option" :aria-selected="index === slash.index"
        @mousedown.prevent @click="choose(choice)" @pointermove="slash.index = index"
      >
        <span>{{ choice.label }}</span>
        <span class="slash-hint">{{ choice.hint }}</span>
      </div>
    </div>
    <input
      ref="fileInput" class="sr-only" type="file" tabindex="-1" aria-hidden="true" multiple
      accept="image/png,image/jpeg,image/webp" @change="pickImages"
    />
    <p class="rich-text-status" role="status">{{ uploading ? '正在上传图片…' : '' }}</p>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

<style>
/* The editor's DOM is drawn by ProseMirror rather than Vue, so these rules are global and scoped by class. They
   replace the stylesheet TipTap would inject, which the content security policy does not allow. */
.rich-text {
  position: relative;
  min-height: 1.5em;
  padding-bottom: var(--space-8);
  outline: none;
  color: var(--ink);
  font-size: var(--text-body);
  line-height: 1.5;
  white-space: pre-wrap;
  white-space: break-spaces;
  overflow-wrap: break-word;
  font-variant-ligatures: none;
}

.rich-text [contenteditable="false"] {
  white-space: normal;
}

.rich-text > * + * {
  margin-top: var(--space-1);
}

.rich-text p {
  min-height: 1.5em;
}

.rich-text :is(h2, h3, h4) {
  margin-top: var(--space-6);
  margin-bottom: var(--space-1);
  font-weight: 600;
  line-height: 1.3;
}

.rich-text h2 { font-size: var(--text-h1); }
.rich-text h3 { font-size: var(--text-h2); }
.rich-text h4 { font-size: var(--heading-size); }

.rich-text :is(ul, ol) {
  padding-inline-start: 1.6em;
}

.rich-text li + li {
  margin-top: 2px;
}

.rich-text ul[data-type="taskList"] {
  padding-inline-start: 0;
  list-style: none;
}

.rich-text li[data-type="taskItem"] {
  display: flex;
  align-items: flex-start;
  gap: var(--space-2);
}

.rich-text li[data-type="taskItem"] > label {
  display: grid;
  place-items: center;
  flex: none;
  width: 24px;
  height: 1.5em;
}

.rich-text li[data-type="taskItem"] input {
  width: 16px;
  height: 16px;
  margin: 0;
  accent-color: var(--accent);
}

.rich-text li[data-type="taskItem"] > div {
  flex: 1;
  min-width: 0;
}

.rich-text li[data-checked="true"] > div {
  color: var(--muted);
  text-decoration: line-through;
}

.rich-text blockquote {
  padding-inline-start: var(--space-4);
  border-inline-start: 3px solid var(--ink);
}

.rich-text .callout {
  display: flex;
  gap: var(--space-3);
  padding: var(--space-4);
  border: 1px solid transparent;
  border-radius: var(--radius-control);
  background: var(--tag-gray-surface);
}

.rich-text .callout-emoji {
  flex: none;
  font-size: 1.25rem;
  line-height: 1.2;
}

.rich-text .callout-content {
  flex: 1;
  min-width: 0;
}

.rich-text [data-type="details"] {
  display: flex;
  gap: var(--space-1);
}

.rich-text [data-type="details"] > button {
  flex: none;
  width: 24px;
  height: 1.5em;
  padding: 0;
  border: 0;
  border-radius: var(--radius-control);
  background: transparent;
  color: var(--muted);
}

.rich-text [data-type="details"] > button::before {
  content: "▸";
}

.rich-text [data-type="details"].is-open > button::before {
  content: "▾";
}

.rich-text [data-type="details"] > div {
  flex: 1;
  min-width: 0;
}

.rich-text [data-type="details"]:not(.is-open) [data-type="detailsContent"] {
  display: none;
}

.rich-text hr {
  margin-block: var(--space-4);
  border: 0;
  border-top: 1px solid var(--line-strong);
}

.rich-text code {
  padding: 0.1em 0.3em;
  border-radius: var(--radius-control);
  background: var(--surface-hover);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.875em;
}

.rich-text pre {
  padding: var(--space-4);
  overflow-x: auto;
  border-radius: var(--radius-control);
  background: var(--surface-subtle);
  white-space: pre;
}

.rich-text pre code {
  padding: 0;
  background: none;
  color: var(--ink);
}

.rich-text a {
  color: var(--accent-ink);
  text-decoration: underline;
  text-underline-offset: 2px;
  cursor: pointer;
}

.rich-text img {
  display: block;
  max-width: 100%;
  margin-block: var(--space-2);
  border-radius: var(--radius-control);
  outline: 1px solid var(--line);
  outline-offset: -1px;
}

.rich-text img.ProseMirror-selectednode {
  outline: 2px solid var(--focus);
}

.rich-text img.image-failed {
  min-height: 48px;
  background: var(--surface-subtle);
}

.rich-text .is-empty::before {
  content: attr(data-placeholder);
  float: inline-start;
  height: 0;
  color: var(--muted);
  pointer-events: none;
}

.rich-text .ProseMirror-gapcursor {
  position: absolute;
  display: none;
  pointer-events: none;
}

.rich-text .ProseMirror-gapcursor::after {
  content: "";
  position: absolute;
  top: -2px;
  display: block;
  width: 20px;
  border-top: 1px solid var(--ink);
}

.rich-text.ProseMirror-focused .ProseMirror-gapcursor {
  display: block;
}

.rich-text-status:empty + .error-message,
.rich-text-status:not(:empty) {
  margin-top: var(--space-2);
}

.rich-text-status:not(:empty) {
  color: var(--muted);
}

.slash-menu {
  inset: auto;
  width: 280px;
  max-height: min(320px, calc(100dvh - 16px));
  margin: 0;
  padding: var(--space-1);
  overflow: auto;
  overscroll-behavior: contain;
  border: 1px solid transparent;
  border-radius: var(--radius-card);
  background: var(--surface);
  box-shadow: var(--shadow-float);
  color: var(--ink);
}

.slash-option {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-3);
  min-height: 32px;
  padding: var(--space-1) var(--space-2);
  border-radius: var(--radius-control);
  cursor: pointer;
}

.slash-option[aria-selected="true"] {
  background: var(--surface-hover);
}

.slash-hint {
  color: var(--muted);
  font-size: var(--text-caption);
}
</style>

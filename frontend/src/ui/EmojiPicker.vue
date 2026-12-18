<script setup lang="ts">
import { ref, useId } from 'vue'

// A curated set rather than a full emoji library: no dependency, and every entry renders on Windows, macOS,
// Android and Linux. Any other emoji can be typed or pasted into the field.
const emojis = [
  '✨', '🎯', '💼', '🏃', '💰', '🔁', '📚', '🎨', '🏆', '🌱', '🌍', '🚀', '💡', '📝', '📌', '📅',
  '⏰', '✅', '⭐', '🔥', '💪', '🧠', '❤️', '🏠', '🎓', '🎸', '🎹', '📷', '✈️', '⛰️', '🌊', '🌸',
  '🍀', '☀️', '🌙', '⚡', '🎉', '🎁', '🛠️', '💻', '📈', '📊', '🧘', '🚴', '🏊', '🥗', '☕', '🍎',
  '🐶', '🐱', '🌳', '🏖️', '🗺️', '🧭', '🎬', '🎧', '📖', '✍️', '🗂️', '💬', '🤝', '👥', '🙏', '😊',
  '💎', '🏅', '🧩', '🔑', '🔔', '💌', '🛏️', '💊', '🩺', '🔭', '🎤', '🎮', '⚽', '🏀', '🚗', '🏦',
]
const columns = 8

const props = defineProps<{ label: string; current?: string }>()
const emit = defineEmits<{ pick: [emoji: string] }>()
const panel = ref<HTMLElement>()
const trigger = ref<HTMLButtonElement>()
const custom = ref('')
const id = useId()
const focused = ref(0)

function place(event: Event) {
  if ((event as ToggleEvent).newState !== 'open' || !panel.value || !trigger.value) return
  const anchor = trigger.value.getBoundingClientRect()
  const { offsetWidth: width, offsetHeight: height } = panel.value
  const fitsBelow = anchor.bottom + 4 + height <= window.innerHeight - 8 || anchor.top - 4 - height < 8
  panel.value.style.left = `${Math.max(8, Math.min(anchor.left, window.innerWidth - width - 8))}px`
  panel.value.style.top = `${fitsBelow ? anchor.bottom + 4 : anchor.top - 4 - height}px`
  focused.value = Math.max(0, emojis.indexOf(props.current ?? ''))
  panel.value.querySelectorAll<HTMLElement>('.emoji-option')[focused.value]?.focus()
}

function pick(emoji: string) {
  panel.value?.hidePopover()
  trigger.value?.focus({ preventScroll: true })
  emit('pick', emoji)
}

function pickTyped() {
  const [first] = new Intl.Segmenter().segment(custom.value.trim())
  if (first && /\p{Extended_Pictographic}/u.test(first.segment)) pick(first.segment)
  custom.value = ''
}

// The grid is one Tab stop; arrow keys move within it.
function move(event: KeyboardEvent) {
  const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns, ArrowUp: -columns }[event.key]
  if (step === undefined) return
  event.preventDefault()
  focused.value = Math.min(emojis.length - 1, Math.max(0, focused.value + step))
  panel.value?.querySelectorAll<HTMLElement>('.emoji-option')[focused.value]?.focus()
}
</script>

<template>
  <button ref="trigger" type="button" class="emoji-trigger" :aria-label="label" :popovertarget="id">
    <slot />
  </button>
  <div :id="id" ref="panel" class="emoji-panel" popover role="dialog" :aria-label="label" @toggle="place">
    <div class="emoji-grid" role="group" aria-label="常用图标" @keydown="move">
      <button
        v-for="(emoji, index) in emojis" :key="emoji" type="button" class="emoji-option"
        :tabindex="index === focused ? 0 : -1" :aria-pressed="emoji === current" @click="pick(emoji)"
      >{{ emoji }}</button>
    </div>
    <form class="emoji-custom" @submit.prevent="pickTyped">
      <input v-model="custom" aria-label="输入其他 emoji" placeholder="输入其他 emoji" maxlength="16" />
      <button class="ghost-button" type="submit">使用</button>
    </form>
    <button v-if="current" class="ghost-button emoji-remove" type="button" @click="pick('')">移除图标</button>
  </div>
</template>

<style scoped>
.emoji-trigger {
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  padding: 0;
}

.emoji-panel {
  inset: auto;
  width: 336px;
  max-width: calc(100vw - 16px);
  margin: 0;
  padding: var(--space-2);
  overscroll-behavior: contain;
  border: 1px solid transparent;
  border-radius: var(--radius-card);
  background: var(--surface);
  box-shadow: var(--shadow-float);
  color: var(--ink);
}

.emoji-grid {
  display: grid;
  grid-template-columns: repeat(8, 1fr);
}

.emoji-option {
  display: grid;
  place-items: center;
  aspect-ratio: 1;
  border: 0;
  border-radius: var(--radius-control);
  background: transparent;
  font-size: 1.375rem;
  line-height: 1;
}

.emoji-option[aria-pressed="true"] {
  background: var(--surface-selected);
}

@media (hover: hover) {
  .emoji-option:hover {
    background: var(--surface-hover);
  }
}

.emoji-custom {
  display: flex;
  gap: var(--space-2);
  margin-top: var(--space-2);
}

.emoji-custom input {
  flex: 1;
  min-width: 0;
  min-height: 32px;
  padding: 0 var(--space-2);
  border: 1px solid var(--control-border);
  border-radius: var(--radius-control);
  background: var(--field-surface);
  color: var(--ink);
}

.emoji-remove {
  width: 100%;
  margin-top: var(--space-1);
  color: var(--muted);
}
</style>

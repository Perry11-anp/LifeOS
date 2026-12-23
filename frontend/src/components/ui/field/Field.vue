<script setup lang="ts">
import { computed, nextTick, ref, useId } from 'vue'
import { t } from '@/i18n'
import { provideField } from './context'
import { focusFirstInvalid } from './focus'

const props = defineProps<{ label: string; hint?: string; optional?: boolean; hideLabel?: boolean; /** Several controls under one label, such as a SegmentedControl, which name themselves. */ group?: boolean }>()

const id = useId()
const error = ref('')
provideField({
  id,
  describedBy: computed(() => error.value ? `${id}-error` : props.hint ? `${id}-hint` : undefined),
  invalid: computed(() => Boolean(error.value)),
  recheck: () => void nextTick(recheck),
})

type Control = HTMLInputElement | HTMLTextAreaElement
let refused: Control | undefined

// The browser still checks required, min, max and the rest. Its own bubble speaks the browser's language and covers the
// next field, so the reason is shown under the field in the language of the app.
function explain(event: Event) {
  event.preventDefault()
  const control = refused = event.target as Control
  focusFirstInvalid(document.getElementById(id) ?? control)
  const { validity } = control
  const min = control.getAttribute('min')
  const max = control.getAttribute('max')
  if (validity.valueMissing) error.value = t('field.required')
  else if (validity.badInput) error.value = t('field.number')
  else if ((validity.rangeUnderflow || validity.rangeOverflow) && min && max) error.value = t('field.range', { min, max })
  else if (validity.rangeUnderflow) error.value = t('field.min', { min })
  else if (validity.rangeOverflow) error.value = t('field.max', { max })
  else if (validity.stepMismatch) error.value = t('field.step', { step: control.getAttribute('step') ?? 1 })
  else if (validity.typeMismatch) error.value = t('field.email')
  else error.value = t('field.invalid')
}

function recheck() {
  if (error.value && refused?.validity.valid) error.value = ''
}
</script>

<template>
  <div class="grid min-w-0 content-start gap-1" @invalid.capture="explain" @input="recheck" @change="recheck">
    <component :is="group ? 'span' : 'label'" :id="`${id}-label`" :for="group ? undefined : id" :class="hideLabel ? 'sr-only' : 'text-caption font-medium text-muted-foreground'">
      {{ label }}<span v-if="optional" class="font-normal text-faint-foreground"> · {{ t('field.optional') }}</span>
    </component>
    <slot />
    <p v-if="error" :id="`${id}-error`" class="text-caption text-destructive" role="alert">{{ error }}</p>
    <p v-else-if="hint" :id="`${id}-hint`" class="text-caption text-faint-foreground">{{ hint }}</p>
  </div>
</template>

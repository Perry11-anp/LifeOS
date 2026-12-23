<script setup lang="ts">
import { ref, watch } from 'vue'
import type { HTMLAttributes } from 'vue'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import { cn } from '@/lib/utils'
import { Button } from '../button'
import { Calendar } from '../calendar'
import { useField } from '../field'
import { Icon } from '../icon'
import { controlClass } from '../input'
import { Popover } from '../popover'

defineProps<{
  min?: string
  max?: string
  shortcuts?: readonly { label: string; value: string }[]
  placeholder?: string
  /** Names a picker that stands outside a Field. */
  label?: string
  /** An optional date can be cleared again. */
  required?: boolean
  disabled?: boolean
  class?: HTMLAttributes['class']
}>()
const model = defineModel<string | null>()
const field = useField()
const open = ref(false)
watch(model, () => field?.recheck())

// The arrow keys work at once, and no keyboard slides over the calendar on a phone.
function focusDay(event: Event) {
  event.preventDefault()
  ;(event.target as HTMLElement).querySelector<HTMLElement>('[data-reka-calendar-cell-trigger][tabindex="0"]')?.focus()
}

function clear() {
  model.value = ''
  open.value = false
}
</script>

<template>
  <span class="relative block" :class="$props.class">
    <Popover v-model:open="open" :label="label ?? t('date.choose')" align="start" @open-auto-focus="focusDay">
      <template #trigger>
        <button
          :id="field?.id" type="button" :disabled="disabled" :aria-label="label" :aria-describedby="field?.describedBy.value" :aria-invalid="field?.invalid.value || undefined"
          :class="cn(controlClass, 'flex h-(--control) items-center justify-between gap-1 pr-1 pl-2 text-left')"
        >
          <span class="truncate" :class="{ 'text-faint-foreground': !model }">{{ model ? formatDate(model) : placeholder ?? t('date.choose') }}</span>
          <Icon name="calendar" class="text-faint-foreground" />
        </button>
      </template>
      <Calendar v-model="model" :min="min" :max="max" :shortcuts="shortcuts" @pick="open = false" />
      <Button v-if="!required && model" variant="ghost" size="sm" class="w-full" @click="clear">{{ t('date.clear') }}</Button>
    </Popover>
    <!-- Takes part in the form's own check and in the dialog's look for unsaved changes. -->
    <input
      tabindex="-1" aria-hidden="true" :required="required" :value="model ?? ''" :disabled="disabled"
      class="pointer-events-none absolute inset-0 -z-1 size-full opacity-0"
    />
  </span>
</template>

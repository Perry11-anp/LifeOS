<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { HTMLAttributes } from 'vue'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import { cn } from '@/lib/utils'
import { Button } from '../button'
import { Calendar } from '../calendar'
import { useField } from '../field'
import { Icon } from '../icon'
import { controlClass, plainControlClass } from '../input'
import { Popover } from '../popover'

const props = defineProps<{
  min?: string
  max?: string
  shortcuts?: readonly { label: string; value: string }[]
  placeholder?: string
  /** Names a picker that stands outside a Field. */
  label?: string
  /** An optional date can be cleared again. */
  required?: boolean
  disabled?: boolean
  /** Without a box of its own, for use inside a PeriodNav. */
  plain?: boolean
  class?: HTMLAttributes['class']
}>()
const model = defineModel<string | null>()
const field = useField()
const open = ref(false)
const text = computed(() => model.value ? formatDate(model.value) : props.placeholder ?? t('date.choose'))
watch(model, () => field?.recheck())

function clear() {
  model.value = ''
  open.value = false
}
</script>

<template>
  <span class="relative block" :class="$props.class">
    <Popover v-model:open="open" :label="label ?? t('date.choose')" align="start" @open-auto-focus.prevent>
      <template #trigger>
        <button
          :id="field?.id" type="button" :disabled="disabled" :aria-label="label && `${label} ${text}`" :aria-labelledby="field && `${field.id}-label ${field.id}-value`"
          :aria-describedby="field?.describedBy.value" :aria-invalid="field?.invalid.value || undefined"
          :class="cn('flex items-center gap-1 text-left', plain ? [plainControlClass, 'h-6 px-2'] : [controlClass, 'h-(--control) justify-between pr-1 pl-2'])"
        >
          <span :id="field && `${field.id}-value`" class="truncate" :class="{ 'text-faint-foreground': !model }">{{ text }}</span>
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

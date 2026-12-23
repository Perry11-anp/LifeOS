<script setup lang="ts" generic="T">
import { computed, ref } from 'vue'
import type { HTMLAttributes } from 'vue'
import {
  SelectContent, SelectGroup, SelectItem, SelectItemIndicator, SelectItemText, SelectLabel, SelectPortal, SelectRoot, SelectTrigger,
} from 'reka-ui'
import { t } from '@/i18n'
import { useOverlay } from '@/composables/overlay'
import { cn } from '@/lib/utils'
import { useField } from '../field'
import { Icon } from '../icon'
import { controlClass, plainControlClass } from '../input'
import type { SelectOption } from './types'

const props = defineProps<{
  options: readonly SelectOption<T>[]
  placeholder?: string
  /** Names a select that stands outside a Field. */
  label?: string
  required?: boolean
  disabled?: boolean
  /** Without a box of its own, for use inside a PeriodNav. */
  plain?: boolean
  class?: HTMLAttributes['class']
}>()
const model = defineModel<T>()
const field = useField()
const open = ref(false)
useOverlay(() => open.value, () => { open.value = false })

// Values can be numbers, null or any other type. Reka gets each option's place in the list, which is always a valid key.
const selected = computed(() => props.options.findIndex((option) => option.value === model.value))
const current = computed(() => props.options[selected.value])
const groups = computed(() => {
  const list: { label?: string; items: { option: SelectOption<T>; index: number }[] }[] = []
  props.options.forEach((option, index) => {
    const last = list[list.length - 1]
    if (last && last.label === option.group) last.items.push({ option, index })
    else list.push({ label: option.group, items: [{ option, index }] })
  })
  return list
})

function choose(index: unknown) {
  const option = props.options[Number(index)]
  if (option) model.value = option.value
  field?.recheck()
}
</script>

<template>
  <SelectRoot v-model:open="open" :model-value="selected === -1 ? undefined : String(selected)" :disabled="disabled" @update:model-value="choose">
    <span class="relative block" :class="$props.class">
      <SelectTrigger
        :id="field?.id" :aria-label="label" :aria-describedby="field?.describedBy.value" :aria-invalid="field?.invalid.value || undefined"
        :class="cn('flex items-center gap-1 text-left', plain ? [plainControlClass, 'h-6 px-2'] : [controlClass, 'h-(--control) justify-between pr-1 pl-2'])"
      >
        <span class="truncate" :class="{ 'text-faint-foreground': !current }">{{ current?.label ?? placeholder ?? t('common.choose') }}</span>
        <Icon name="chevronDown" class="text-faint-foreground" />
      </SelectTrigger>
      <!-- Takes part in the form's own check and in the dialog's look for unsaved changes. -->
      <input
        tabindex="-1" aria-hidden="true" :required="required" :value="current ? selected : ''" :disabled="disabled"
        class="pointer-events-none absolute inset-0 -z-1 size-full opacity-0"
      />
    </span>
    <SelectPortal>
      <SelectContent
        position="popper" :side-offset="6" :collision-padding="12" :body-lock="false"
        class="frost-popover z-50 max-h-(--reka-select-content-available-height) min-w-(--reka-select-trigger-width) max-w-[min(420px,calc(100vw-24px))] origin-(--reka-select-content-transform-origin) overflow-y-auto overscroll-contain rounded-popover p-1 shadow-popover outline-none data-[state=closed]:animate-pop-out data-[state=open]:animate-pop-in"
      >
        <SelectGroup v-for="(group, place) in groups" :key="place">
          <SelectLabel v-if="group.label" class="px-2 pt-2 pb-1 text-micro font-medium text-faint-foreground">{{ group.label }}</SelectLabel>
          <SelectItem
            v-for="{ option, index } in group.items" :key="index" :value="String(index)" :disabled="option.disabled" :text-value="option.label"
            class="flex min-h-(--control-sm) cursor-default items-center gap-2 rounded-control py-1 pr-1 pl-2 text-body outline-none select-none data-[disabled]:text-disabled-foreground data-[highlighted]:bg-accent data-[state=checked]:font-medium"
          >
            <SelectItemText class="min-w-0 flex-1 wrap-anywhere">{{ option.label }}</SelectItemText>
            <span class="grid size-3 shrink-0 place-items-center text-primary-ink"><SelectItemIndicator><Icon name="check" /></SelectItemIndicator></span>
          </SelectItem>
        </SelectGroup>
      </SelectContent>
    </SelectPortal>
  </SelectRoot>
</template>

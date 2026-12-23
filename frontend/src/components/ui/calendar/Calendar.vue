<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, useTemplateRef, watch } from 'vue'
import { parseDate } from '@internationalized/date'
import type { DateValue } from '@internationalized/date'
import {
  CalendarCell, CalendarCellTrigger, CalendarGrid, CalendarGridBody, CalendarGridHead, CalendarGridRow, CalendarHeadCell,
  CalendarNext, CalendarPrev, CalendarRoot,
} from 'reka-ui'
import { locale, t } from '@/i18n'
import { formatMonth, today } from '@/i18n/format'
import { Button, IconButton } from '../button'
import { Input } from '../input'

/** Dates are YYYY-MM-DD; `shortcuts` are offered above the month, today by default. */
const props = defineProps<{ min?: string; max?: string; shortcuts?: readonly { label: string; value: string }[] }>()
const model = defineModel<string | null>()
const emit = defineEmits<{ pick: [date: string] }>()

const date = computed(() => model.value ? parseDate(model.value) : undefined)
const month = shallowRef<DateValue>(parseDate(model.value || today()))
watch(date, (value) => { if (value) month.value = value })
const typed = ref('')
const shortcuts = computed(() => (props.shortcuts ?? [{ label: t('date.today'), value: today() }]).filter((item) => allowed(item.value)))

function allowed(value: string) {
  return (!props.min || value >= props.min) && (!props.max || value <= props.max)
}

function pick(value: string) {
  model.value = value
  typed.value = ''
  emit('pick', value)
}

// A far date is typed faster than reached month by month: 1998-5-3, 1998/05/03 and 19980503 all work.
const typedDate = computed(() => {
  const parts = /^(\d{4})[-/. ]?(\d{1,2})[-/. ]?(\d{1,2})$/.exec(typed.value.trim())
  if (!parts) return ''
  try {
    const value = parseDate(`${parts[1]}-${parts[2]!.padStart(2, '0')}-${parts[3]!.padStart(2, '0')}`).toString()
    return allowed(value) ? value : ''
  } catch {
    return ''
  }
})
watch(typedDate, (value) => { if (value) month.value = parseDate(value) })

// The arrow keys work at once, and no keyboard slides over the calendar on a phone.
const root = useTemplateRef('root')
onMounted(() => root.value?.querySelector<HTMLElement>('[data-reka-calendar-cell-trigger][tabindex="0"]')?.focus({ preventScroll: true }))
</script>

<template>
  <div ref="root" class="grid w-[min(306px,calc(100vw-36px))] gap-1 pointer-coarse:w-[min(348px,calc(100vw-36px))]">
    <form class="flex gap-1" @submit.prevent.stop="typedDate && pick(typedDate)">
      <Input v-model="typed" class="flex-1" :aria-label="t('date.type')" :placeholder="t('date.typePlaceholder')" inputmode="numeric" />
      <Button v-if="typedDate" type="submit" variant="primary">{{ t('common.confirm') }}</Button>
    </form>
    <div v-if="shortcuts.length" class="flex gap-1">
      <Button v-for="item in shortcuts" :key="item.value" size="sm" class="flex-1 px-1" @click="pick(item.value)">{{ item.label }}</Button>
    </div>
    <CalendarRoot
      v-slot="{ weekDays, grid }" v-model:placeholder="month" :model-value="date" :locale="locale" prevent-deselect fixed-weeks weekday-format="narrow"
      :min-value="min ? parseDate(min) : undefined" :max-value="max ? parseDate(max) : undefined"
      @update:model-value="$event && pick($event.toString())"
    >
      <div class="flex items-center justify-between">
        <CalendarPrev as-child><IconButton icon="chevronLeft" :label="t('date.previousMonth')" /></CalendarPrev>
        <p class="font-semibold" aria-live="polite">{{ formatMonth(month.toString()) }}</p>
        <CalendarNext as-child><IconButton icon="chevronRight" :label="t('date.nextMonth')" /></CalendarNext>
      </div>
      <CalendarGrid v-for="view in grid" :key="view.value.toString()" class="w-full table-fixed border-collapse">
        <CalendarGridHead>
          <CalendarGridRow><CalendarHeadCell v-for="(day, index) in weekDays" :key="index" class="h-4 p-0 text-micro font-normal text-faint-foreground">{{ day }}</CalendarHeadCell></CalendarGridRow>
        </CalendarGridHead>
        <CalendarGridBody>
          <CalendarGridRow v-for="(week, index) in view.rows" :key="index">
            <CalendarCell v-for="day in week" :key="day.toString()" :date="day" class="p-0">
              <CalendarCellTrigger
                :day="day" :month="view.value"
                class="focus-ring mx-auto grid size-(--control-sm) max-w-full cursor-pointer place-items-center rounded-full tabular-nums transition-colors data-outside-view:text-faint-foreground data-today:font-semibold data-today:not-data-selected:text-primary-ink hover:bg-accent data-disabled:cursor-not-allowed data-disabled:text-disabled-foreground data-selected:bg-primary data-selected:text-primary-foreground"
              />
            </CalendarCell>
          </CalendarGridRow>
        </CalendarGridBody>
      </CalendarGrid>
    </CalendarRoot>
  </div>
</template>

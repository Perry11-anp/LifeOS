<script setup lang="ts">
import { Button } from '@/components/ui/button'
import { Calendar } from '@/components/ui/calendar'
import { Popover } from '@/components/ui/popover'
import { t } from '@/i18n'

/** The button it opens next to; undefined while it is closed. */
const anchor = defineModel<HTMLElement>('anchor')
const props = defineProps<{ label: string; date: string | null; min?: string; shortcuts?: readonly { label: string; value: string }[]; clearable?: boolean }>()
/** Another day than the one it had; '' after clearing it. */
const emit = defineEmits<{ pick: [date: string] }>()

function pick(date: string) {
  anchor.value = undefined
  if (date !== (props.date ?? '')) emit('pick', date)
}
</script>

<!-- Changes one date in one tap, without opening a form. The date it has is the one marked. -->
<template>
  <Popover v-if="anchor" open :anchor="anchor" :label="label" align="end" @open-auto-focus.prevent @update:open="$event || (anchor = undefined)">
    <Calendar :model-value="date" :min="min" :shortcuts="shortcuts?.filter(({ value }) => value !== date)" @pick="pick" />
    <Button v-if="clearable && date" variant="ghost" size="sm" class="w-full" @click="pick('')">{{ t('date.clear') }}</Button>
  </Popover>
</template>

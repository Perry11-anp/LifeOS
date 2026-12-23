<script setup lang="ts">
import { computed, ref } from 'vue'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Panel } from '@/components/ui/panel'
import { RowActions } from '@/components/ui/row'
import { toast } from '@/components/ui/toast'
import { confirmDelete } from '@/composables/delete'
import { useSaving } from '@/composables/records'
import { t } from '@/i18n'
import { formatMonth } from '@/i18n/format'
import { money, moneyInput, parseAmount, saveCashFlow } from '@/wealth'
import type { CashFlow, WealthMonth } from '@/wealth'
import AmountInput from './AmountInput.vue'

const props = defineProps<{ record: WealthMonth; refresh: () => Promise<void> }>()
const { saving, formError, save } = useSaving(props.refresh)
const fields = ['income', 'expenses'] as const
// Only what was typed is kept here and sent; the rest shows what is saved.
const draft = ref<Partial<Record<keyof CashFlow, string>>>({})
const changed = computed(() => fields.some((field) => draft.value[field] !== undefined && draft.value[field] !== moneyInput(props.record[field])))

async function submit() {
  const saved = await save(async () => {
    await saveCashFlow(props.record.month, Object.fromEntries(Object.entries(draft.value).map(([field, value]) => [field, parseAmount(value)])))
    draft.value = {}
  })
  if (saved) toast(t('wealth.cashFlowSaved', { month: formatMonth(props.record.month) }))
}

async function remove(anchor: HTMLElement) {
  const { month } = props.record
  const name = t('wealth.cashFlowOf', { month: formatMonth(month) })
  if (!await confirmDelete({ name, anchor, remove: () => saveCashFlow(month, { income: null, expenses: null }) })) return
  draft.value = {}
  await props.refresh()
}
</script>

<template>
  <Panel :title="t('wealth.cashFlow')" :note="record.surplus === null ? undefined : t('wealth.surplusOf', { amount: money(record.surplus) })">
    <template v-if="record.income !== null || record.expenses !== null" #actions>
      <RowActions visible :name="t('wealth.cashFlow')" :disabled="saving" :items="[{ label: t('wealth.clearCashFlow'), icon: 'trash', destructive: true, run: (anchor) => void remove(anchor) }]" />
    </template>
    <form class="grid gap-3 md:grid-cols-[1fr_1fr_auto] md:items-end" novalidate @submit.prevent="submit">
      <Field v-for="field in fields" :key="field" :label="t(`wealth.${field}`)">
        <AmountInput :model-value="draft[field] ?? moneyInput(record[field])" :disabled="saving" @update:model-value="draft[field] = $event" />
      </Field>
      <Button type="submit" variant="primary" :disabled="!changed" :loading="saving">{{ t('wealth.saveCashFlow') }}</Button>
    </form>
    <p v-if="formError" class="text-destructive" role="alert">{{ formError }}</p>
  </Panel>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import AddMenu from '@/components/AddMenu.vue'
import { Button } from '@/components/ui/button'
import { FormDialog } from '@/components/ui/dialog'
import type { MenuItem } from '@/components/ui/dropdown-menu'
import { EmptyState } from '@/components/ui/empty-state'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Panel } from '@/components/ui/panel'
import { RowActions } from '@/components/ui/row'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { Stat } from '@/components/ui/stat'
import { toast } from '@/components/ui/toast'
import { confirmDelete } from '@/composables/delete'
import { drop, put, useForm, useSaving } from '@/composables/records'
import type { Records } from '@/composables/records'
import { t } from '@/i18n'
import { formatMonth } from '@/i18n/format'
import { newId, recordKey, withRealIds } from '@/new-records'
import { deleteWealthReview, money, moneyInput, parseAmount, saveReview, saveWealthItem, wealthKinds } from '@/wealth'
import type { ReviewOperation, WealthItem, WealthMonth, WealthYear } from '@/wealth'
import AmountInput from './AmountInput.vue'

const props = defineProps<{ record: WealthMonth; items: WealthItem[]; records: Records<WealthYear> }>()
const { saving, formError, save } = useSaving(() => props.records.load())

// By the key of an item, which stays the same when a new one gets its id.
const draft = ref<Record<number, string>>({})
const saved = computed(() => props.record.draft ?? props.record.confirmed?.balances ?? {})
const edited = computed(() => Object.entries(draft.value).some(([id, value]) => value !== moneyInput(saved.value[Number(withRealIds(id))])))
const sections = computed(() => wealthKinds.map((kind) => ({ kind, items: props.items.filter((item) => item.kind === kind) })).filter(({ items }) => items.length))
const state = computed(() => {
  if (props.record.draft) return t(props.record.confirmed ? 'wealth.state.correcting' : 'wealth.state.draft')
  return t(props.record.confirmed ? 'wealth.state.confirmed' : 'wealth.state.open')
})

async function submit(operation: ReviewOperation) {
  const month = formatMonth(props.record.month)
  const done = await save(async () => {
    const balances = operation === 'carry' ? {} : Object.fromEntries(Object.entries(draft.value).map(([id, value]) => [id, parseAmount(value)]))
    await saveReview(props.record.month, operation, balances)
  })
  if (!done) return
  draft.value = {}
  toast(t(`wealth.reviewSaved.${operation}`, { month }))
}

const reviewActions = computed<MenuItem[]>(() => {
  const { month, draft: started, confirmed } = props.record
  const remove = async (stage: 'draft' | 'confirmed', anchor: HTMLElement) => {
    if (!await confirmDelete({
      name: t(stage === 'draft' ? 'wealth.draftOf' : 'wealth.reviewOf', { month: formatMonth(month) }), anchor,
      description: stage === 'confirmed' ? t('wealth.deleteReviewNote') : undefined, remove: () => deleteWealthReview(month, stage),
    })) return
    draft.value = {}
    await props.records.load()
  }
  return [
    ...(started ? [{ label: t('wealth.deleteDraft'), icon: 'undo' as const, destructive: true, run: (anchor: HTMLElement) => void remove('draft', anchor) }] : []),
    ...(confirmed ? [{ label: t('wealth.deleteReview'), icon: 'trash' as const, destructive: true, run: (anchor: HTMLElement) => void remove('confirmed', anchor) }] : []),
  ]
})

// ---------- The accounts and debts that are counted ----------
const form = useForm<{ id?: number; name: string; kind: WealthItem['kind'] }>()
const kindOptions = computed(() => wealthKinds.map((value) => ({ value, label: t(`wealth.kind.${value}`) })))

function openItem(item?: WealthItem) {
  form.open({ id: item?.id, name: item?.name ?? '', kind: item?.kind ?? 'asset' })
}

function submitItem() {
  const { id = newId(), name: entered, kind } = form.draft!
  const name = entered.trim()
  // The kind of an item is fixed once it is counted.
  const values = form.draft!.id ? { name } : { name, kind }
  void form.send(() => props.records.apply(() => saveWealthItem(values, id), ({ items }) => put(items, { id, name, kind })))
}

async function removeItem({ id, name }: WealthItem, anchor: HTMLElement) {
  if (!await confirmDelete({ name, description: t('wealth.deleteItemNote'), anchor, record: { resource: 'wealth-items', id } })) return
  delete draft.value[recordKey('wealth-items', id)]
  await props.records.load(({ items }) => drop(items, id))
}
</script>

<template>
  <Panel :title="t('wealth.review')" :note="state">
    <template #actions>
      <RowActions visible :name="t('wealth.review')" :disabled="saving" :items="reviewActions" />
      <AddMenu :label="t('wealth.addItem')" :items="[{ label: t('wealth.addItem'), run: () => openItem() }]" />
    </template>
    <div v-if="record.confirmed" class="grid grid-cols-2 gap-3 md:grid-cols-3">
      <Stat :label="t('wealth.netWorth')" :value="money(record.confirmed.netWorth)" class="max-md:col-span-2" />
      <Stat :label="t('wealth.kind.asset')" :value="money(record.confirmed.assets)" />
      <Stat :label="t('wealth.kind.liability')" :value="money(record.confirmed.liabilities)" />
    </div>
    <EmptyState v-if="!items.length" icon="wallet" :title="t('wealth.noItems')" :description="t('wealth.noItemsHint')">
      <Button variant="primary" icon="plus" @click="openItem()">{{ t('wealth.addItem') }}</Button>
    </EmptyState>
    <form v-else class="grid gap-3" novalidate @submit.prevent="submit('confirm')">
      <Button v-if="record.canCarry" class="justify-self-start" size="sm" icon="repeat" :disabled="edited || saving" @click="submit('carry')">{{ t('wealth.carry') }}</Button>
      <fieldset v-for="section in sections" :key="section.kind" :disabled="saving">
        <legend class="mb-1 text-caption text-muted-foreground">{{ t(`wealth.kind.${section.kind}`) }}</legend>
        <ul class="grid gap-1">
          <!-- The name and its amount side by side, like on a paper form. -->
          <li v-for="item in section.items" :key="recordKey('wealth-items', item.id)" class="group/row grid grid-cols-[minmax(0,1fr)_minmax(0,150px)_auto] items-center gap-x-2">
            <label :for="`balance-${item.id}`" class="font-medium wrap-anywhere">{{ item.name }}</label>
            <AmountInput :id="`balance-${item.id}`" :model-value="draft[recordKey('wealth-items', item.id)] ?? moneyInput(saved[item.id])" :disabled="saving" @update:model-value="draft[recordKey('wealth-items', item.id)] = $event" />
            <RowActions
              :name="item.name" :disabled="saving" :items="[
                { label: t('wealth.renameItem'), icon: 'edit', run: () => openItem(item) },
                { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeItem(item, anchor) },
              ]"
            />
          </li>
        </ul>
      </fieldset>
      <p v-if="formError" class="text-destructive" role="alert">{{ formError }}</p>
      <div class="grid grid-cols-2 gap-2 md:flex md:justify-end">
        <Button :disabled="!edited" :loading="saving" @click="submit('draft')">{{ t('wealth.saveDraft') }}</Button>
        <Button type="submit" variant="primary" :disabled="Boolean(record.confirmed) && !record.draft && !edited" :loading="saving">{{ t(record.confirmed ? 'wealth.confirmCorrection' : 'wealth.confirm') }}</Button>
      </div>
    </form>
    <FormDialog
      :open="Boolean(form.draft)" :title="t(form.draft?.id ? 'wealth.renameItem' : 'wealth.addItem')" :submit-label="t('wealth.saveItem')" :error="form.error"
      @submit="submitItem" @close="form.close()"
    >
      <template v-if="form.draft">
        <Field v-if="!form.draft.id" :label="t('wealth.itemKind')" group><SegmentedControl v-model="form.draft.kind" :label="t('wealth.itemKind')" :options="kindOptions" /></Field>
        <Field :label="t('wealth.itemName')"><Input v-model="form.draft.name" maxlength="200" required autofocus /></Field>
      </template>
    </FormDialog>
  </Panel>
</template>

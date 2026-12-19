<script setup lang="ts">
import { computed, ref } from 'vue'
import AppIcon from './AppIcon.vue'
import DeleteRecordButton from './DeleteRecordButton.vue'
import RowMoreButton from './RowMoreButton.vue'
import TaskProgress from './TaskProgress.vue'
import {
  createWealthItem, deleteWealthReview, money, moneyInput, monthLabel, parseAmount, renameWealthItem, saveCashFlow, saveReview,
} from '../wealth'
import type { CashFlow, ReviewOperation, WealthItem, WealthMonth } from '../wealth'

const props = defineProps<{ record: WealthMonth; items: WealthItem[]; refresh: () => Promise<void> }>()
const cashDraft = ref<Partial<Record<keyof CashFlow, string>>>({})
const balanceDraft = ref<Record<number, string>>({})
const itemName = ref('')
const itemKind = ref<WealthItem['kind']>('asset')
const editingItem = ref<WealthItem>()
const busy = ref(false)
const openItem = ref<number>()
const notice = ref('')
const error = ref('')

const savedBalances = computed(() => props.record.draft ?? props.record.confirmed?.balances ?? {})
const completedSteps = computed(() => Number(props.record.income !== null)
  + Number(props.record.expenses !== null) + Number(props.record.confirmed !== null))
const sections = computed(() => [
  { name: '资产余额', items: props.items.filter((item) => item.kind === 'asset') },
  { name: '剩余欠款', items: props.items.filter((item) => item.kind === 'liability') },
].filter((section) => section.items.length))

async function submit(operation: () => Promise<void>, message: string) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await operation()
    await props.refresh()
    notice.value = message
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

function saveIncomeAndExpenses() {
  void submit(async () => {
    const changes: Partial<CashFlow> = {}
    for (const field of ['income', 'expenses'] as const) {
      const value = cashDraft.value[field]
      if (value !== undefined) changes[field] = parseAmount(value)
    }
    await saveCashFlow(props.record.month, changes)
    cashDraft.value = {}
  }, '本月收支已保存。')
}

function saveBalances(operation: ReviewOperation) {
  const messages = {
    carry: '已沿用上月余额，草稿已保存。',
    draft: '盘点草稿已保存。',
    confirm: '月末盘点已确认。',
  }
  void submit(async () => {
    const changes: Record<number, number | null> = {}
    if (operation !== 'carry') {
      for (const [item, value] of Object.entries(balanceDraft.value)) {
        changes[Number(item)] = parseAmount(value)
      }
    }
    await saveReview(props.record.month, operation, changes)
    balanceDraft.value = {}
  }, messages[operation])
}

function startRename(item: WealthItem) {
  editingItem.value = item
  itemName.value = item.name
  itemKind.value = item.kind
}

function clearItemForm() {
  editingItem.value = undefined
  itemName.value = ''
}

function saveItem() {
  const item = editingItem.value
  void submit(async () => {
    if (item) await renameWealthItem(item.id, itemName.value)
    else await createWealthItem(itemName.value, itemKind.value)
    clearItemForm()
  }, item ? '项目名称已更新。' : '盘点项目已添加。')
}

function cashFlowDeleted() {
  cashDraft.value = {}
  void props.refresh()
}

function reviewDeleted() {
  balanceDraft.value = {}
  void props.refresh()
}

function itemDeleted(id: number) {
  delete balanceDraft.value[id]
  if (editingItem.value?.id === id) clearItemForm()
  void props.refresh()
}
</script>

<template>
  <section class="panel planning-panel wealth-editor" aria-labelledby="wealth-month-heading">
    <h2 id="wealth-month-heading">{{ monthLabel(record.month) }} · 月度录入</h2>
    <TaskProgress label="本月财务事项进度" :completed="completedSteps" :total="3" />
    <p class="planning-meta">录入收入、录入支出和确认盘点各计一项。</p>
    <section class="planning-subsection" aria-labelledby="wealth-cash-flow">
      <div class="planning-header">
        <h3 id="wealth-cash-flow">月度收支</h3>
        <p class="planning-meta money-value">本月结余 {{ money(record.surplus) }}</p>
      </div>
      <form class="planning-form" @submit.prevent="saveIncomeAndExpenses">
        <label v-for="field in (['income', 'expenses'] as const)" :key="field">
          {{ field === 'income' ? '本月收入（元）' : '本月支出（元）' }}
          <input
            type="text" inputmode="decimal" maxlength="13" autocomplete="off" :disabled="busy"
            :value="cashDraft[field] ?? moneyInput(record[field])"
            @input="cashDraft[field] = ($event.target as HTMLInputElement).value"
          />
        </label>
        <div class="planning-actions planning-wide">
          <button type="submit" class="primary-button" :disabled="busy || !Object.keys(cashDraft).length">保存收支</button>
          <DeleteRecordButton
            v-if="record.income !== null || record.expenses !== null" label="删除本月收支"
            details="本月已录入的收入和支出都会清除。"
            :disabled="busy" :remove="() => saveCashFlow(record.month, { income: null, expenses: null })"
            @deleted="cashFlowDeleted"
          />
        </div>
      </form>
    </section>

    <section class="planning-subsection" aria-labelledby="wealth-balance">
      <div class="planning-header">
        <h3 id="wealth-balance">月末资产负债</h3>
        <p class="planning-meta">
          {{ record.draft ? (record.confirmed ? '有待确认的更正' : '草稿待确认') : record.confirmed ? '已确认' : '待盘点' }}
        </p>
      </div>
      <p v-if="record.confirmed" class="planning-meta">
        资产 {{ money(record.confirmed.assets) }} · 欠款 {{ money(record.confirmed.liabilities) }} · 已确认净资产
        {{ money(record.confirmed.netWorth) }}
      </p>
      <div v-if="record.canCarry" class="planning-controls">
        <button
          type="button" class="secondary-button" :disabled="busy || Boolean(Object.keys(balanceDraft).length)"
          @click="saveBalances('carry')"
        >沿用上月已确认余额</button>
      </div>
      <p v-if="!items.length" class="planning-empty">添加资产或负债项目后，就可以填写月末余额。</p>

      <div v-if="record.draft || record.confirmed" class="planning-actions">
        <DeleteRecordButton
          v-if="record.draft" label="删除盘点草稿" :disabled="busy"
          :remove="() => deleteWealthReview(record.month, 'draft')" @deleted="reviewDeleted"
        />
        <DeleteRecordButton
          v-if="record.confirmed" label="删除已确认盘点" :disabled="busy"
          details="本月已确认的余额会从净资产和年度汇总中移除。"
          :remove="() => deleteWealthReview(record.month, 'confirmed')" @deleted="reviewDeleted"
        />
      </div>

      <form v-if="items.length" class="balance-form" @submit.prevent="saveBalances('confirm')">
        <fieldset v-for="section in sections" :key="section.name" class="planning-form" :disabled="busy">
          <legend>{{ section.name }}</legend>
          <div v-for="item in section.items" :key="item.id" class="balance-entry hover-row">
            <label :for="`balance-${item.id}`">{{ item.name }}（元）</label>
            <div class="balance-controls">
              <input
                :id="`balance-${item.id}`" type="text" inputmode="decimal" maxlength="13" autocomplete="off"
                :value="balanceDraft[item.id] ?? moneyInput(savedBalances[item.id])"
                @input="balanceDraft[item.id] = ($event.target as HTMLInputElement).value"
              />
              <div
                :id="`wealth-item-actions-${item.id}`" class="planning-actions row-optional"
                :class="{ expanded: openItem === item.id }" role="group" :aria-label="`${item.name}项目操作`"
              >
                <button
                  type="button" class="icon-button" :aria-label="`更正${item.name}名称`" data-tooltip="更名"
                  @click="startRename(item)"
                ><AppIcon name="edit" /></button>
                <DeleteRecordButton
                  resource="wealth-items" :id="item.id" label="删除项目" :name="item.name"
                  details="会清除此项目在所有月份的余额，并重新计算受影响的净资产。"
                  :disabled="busy" @deleted="itemDeleted(item.id)"
                />
              </div>
              <RowMoreButton
                :expanded="openItem === item.id" :label="`${item.name}项目操作`"
                :controls="`wealth-item-actions-${item.id}`" @toggle="openItem = openItem === item.id ? undefined : item.id"
              />
            </div>
          </div>
        </fieldset>
        <div class="planning-controls">
          <button type="button" class="secondary-button" :disabled="busy" @click="saveBalances('draft')">保存盘点草稿</button>
          <button type="submit" class="primary-button" :disabled="busy">{{ record.confirmed ? '确认更正' : '确认盘点' }}</button>
        </div>
      </form>

      <form class="planning-form project-form" aria-label="资产负债项目" @submit.prevent="saveItem">
        <label>
          项目名称
          <input v-model="itemName" type="text" maxlength="200" :disabled="busy" />
        </label>
        <label>
          项目类别
          <select v-model="itemKind" :disabled="busy || Boolean(editingItem)">
            <option value="asset">资产</option>
            <option value="liability">负债</option>
          </select>
        </label>
        <div class="planning-actions planning-wide">
          <button type="submit" class="secondary-button" :disabled="busy || !itemName.trim()">
            {{ editingItem ? '保存项目名称' : '添加盘点项目' }}
          </button>
          <button v-if="editingItem" type="button" class="secondary-button" :disabled="busy" @click="clearItemForm">取消更名</button>
        </div>
      </form>
    </section>
    <p v-if="error" class="error-message wealth-feedback" role="alert">{{ error }}</p>
    <p v-if="notice" class="planning-meta wealth-feedback" role="status">{{ notice }}</p>
  </section>
</template>

<style scoped>
.balance-form fieldset {
  min-width: 0;
  margin-inline: 0;
  padding: 12px 0 0;
  border: 0;
}

.balance-form legend { padding: 0; color: var(--muted); font-size: var(--text-small); font-weight: 600; }
.balance-controls { display: flex; align-items: center; gap: var(--space-1); margin-top: var(--space-1); }
.balance-controls input { flex: 1; min-width: 0; }
.balance-controls .planning-actions { flex-wrap: nowrap; gap: var(--space-2); }
.project-form { border-top: 1px solid var(--line); padding-top: 16px; }
.wealth-feedback { margin-top: var(--space-3); }
</style>

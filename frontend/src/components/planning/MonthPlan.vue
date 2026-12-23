<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Action } from '@/api'
import ActionForm from '@/components/ActionForm.vue'
import ActionLinker from '@/components/ActionLinker.vue'
import ActionRow from '@/components/ActionRow.vue'
import RecordPicker from '@/components/RecordPicker.vue'
import { Button } from '@/components/ui/button'
import { DropdownMenu } from '@/components/ui/dropdown-menu'
import { EmptyState } from '@/components/ui/empty-state'
import { Facts } from '@/components/ui/facts'
import { TaskProgress } from '@/components/ui/progress'
import { useRecords } from '@/composables/records'
import { RowList } from '@/components/ui/row'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import { createPlannedAction, patchPlannedAction, readPractice } from '@/planning'
import type { AnnualPlanCard } from '@/planning'

const props = defineProps<{ card: AnnualPlanCard['months'][number]; year: number; today: string; currentAction?: number }>()
const emit = defineEmits<{ updated: [] }>()

const month = computed(() => props.card.month)
// This month starts today, another one on its first day.
const firstDay = computed(() => props.today.startsWith(`${month.value.month}-`) ? props.today : `${month.value.month}-01`)
const adding = ref(false)
const linking = ref(false)

async function add(title: string, date: string) {
  await createPlannedAction({ title, date, kind: 'plan', monthGoalId: month.value.id })
  emit('updated')
}

const linkingPractice = ref(false)
const { data: practice, loadError, formError, saving, load, save } = useRecords(readPractice, { immediate: false })
// A practice recorded without being planned has no place in the plan; its own form links it.
const candidates = computed(() => practice.value?.actions
  .filter((action) => action.scheduled !== false && action.monthGoalId !== month.value.id)
  .map((action: Action) => ({
    id: action.id, label: action.title, note: [formatDate(action.date), action.monthGoalId && t('plan.replacesMonth')].filter(Boolean).join(' · '),
  })))

function linkPractice(id: number) {
  void save(async () => {
    await patchPlannedAction(id, { monthGoalId: month.value.id })
    linkingPractice.value = false
    emit('updated')
  })
}
</script>

<!-- What a month goal is about and the to-dos planned for it. -->
<template>
  <div class="grid gap-2">
    <Facts :items="[{ label: t('plan.expected'), value: month.expected }, { label: t('plan.review'), value: month.review }]" />
    <TaskProgress v-if="card.progress.total" :label="t('plan.monthProgress')" :completed="card.progress.completed" :total="card.progress.total" />
    <RowList v-if="card.actions.length">
      <ActionRow
        v-for="action in card.actions" :id="`annual-action-${action.id}`" :key="action.id" :action="action" :hide-source="action.kind !== 'practice'" show-date can-unlink
        :current="action.id === currentAction" @updated="emit('updated')" @deleted="emit('updated')"
      />
    </RowList>
    <EmptyState v-else size="sm" :title="t('plan.noActions')" />
    <div>
      <DropdownMenu
        :items="[
          { label: t('plan.planAction'), icon: 'plus', run: () => { adding = true } },
          { label: t('practice.plan'), icon: 'repeat', to: { name: 'practice', query: { month: month.id, year } } },
          { label: t('action.linkExisting'), icon: 'link', run: () => { linking = true } },
          { label: t('plan.linkPractice'), icon: 'link', run: () => { linkingPractice = true; void load() } },
        ]"
      ><Button size="sm" icon="plus">{{ t('action.add') }}</Button></DropdownMenu>
    </div>
    <ActionForm v-model:open="adding" :title="t('plan.planAction')" :date="firstDay" :save="add" />
    <ActionLinker v-model:open="linking" :source="{ kind: 'plan', sourceId: month.id }" @updated="emit('updated')" />
    <RecordPicker
      :open="linkingPractice" :title="t('plan.linkPractice')" :items="candidates" :empty="t('plan.noPractice')" :busy="saving" :error="loadError || formError"
      @pick="linkPractice" @close="linkingPractice = false" @retry="load"
    />
  </div>
</template>

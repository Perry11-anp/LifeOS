<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import AddMenu from '@/components/AddMenu.vue'
import RecordPicker from '@/components/RecordPicker.vue'
import { EmptyState } from '@/components/ui/empty-state'
import { Panel } from '@/components/ui/panel'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { toast } from '@/components/ui/toast'
import { put, useRecords } from '@/composables/records'
import { t } from '@/i18n'
import { formatYear } from '@/i18n/format'
import { readMoments, setMomentGoal } from '@/library'
import type { Moment } from '@/library'
import type { AnnualGoal } from '@/planning'

const props = defineProps<{ goal: Pick<AnnualGoal, 'id' | 'completed'> }>()
const router = useRouter()
const { data, change } = useRecords(readMoments)
const picking = ref(false)
const linked = computed(() => data.value?.moments.filter((moment) => moment.goalId === props.goal.id) ?? [])
const candidates = computed(() => data.value?.moments.filter((moment) => moment.goalId !== props.goal.id).map((moment) => {
  const owner = data.value?.goals.find(({ id }) => id === moment.goalId)
  return { id: moment.id, label: moment.title, note: [formatYear(moment.year), owner && t('plan.ownedBy', { title: owner.title })].filter(Boolean).join(' · ') }
}))

function link(id: number, goalId: number | null) {
  return change(() => setMomentGoal(id, goalId), ({ moments }) => put(moments, { id, goalId }))
}

function pick(id: number) {
  picking.value = false
  void link(id, props.goal.id)
}

function unlink({ id, title, goalId }: Moment) {
  toast(t('action.unlinked', { title }), { action: { label: t('common.undo'), run: () => void link(id, goalId) } })
  void link(id, null)
}
</script>

<!-- A goal that is done may have become a moment worth keeping. -->
<template>
  <Panel v-if="data && (goal.completed || linked.length)" :title="t('plan.moments')">
    <template v-if="goal.completed" #actions>
      <AddMenu
        :label="t('plan.addMoment')" :items="[
          { label: t('plan.addMoment'), icon: 'star', run: () => void router.push({ name: 'moments', query: { goal: goal.id } }) },
          ...(candidates?.length ? [{ label: t('plan.linkMoment'), icon: 'link' as const, run: () => { picking = true } }] : []),
        ]"
      />
    </template>
    <RowList v-if="linked.length">
      <Row v-for="moment in linked" :key="moment.id" :title="moment.title" :to="{ name: 'moments', query: { year: moment.year, moment: moment.id } }">
        <template #meta><span>{{ formatYear(moment.year) }}</span></template>
        <template #actions><RowActions :name="moment.title" :items="[{ label: t('action.unlink'), icon: 'unlink', run: () => unlink(moment) }]" /></template>
      </Row>
    </RowList>
    <EmptyState v-else size="sm" :title="t('plan.noMoments')" />
    <RecordPicker :open="picking" :title="t('plan.linkMoment')" :items="candidates" :empty="t('plan.noMomentToLink')" @pick="pick" @close="picking = false" />
  </Panel>
</template>

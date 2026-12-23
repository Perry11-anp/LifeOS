<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Action } from '@/api'
import { EmptyState } from '@/components/ui/empty-state'
import { Panel } from '@/components/ui/panel'
import { TaskProgress } from '@/components/ui/progress'
import { RowList } from '@/components/ui/row'
import { put, useForm } from '@/composables/records'
import type { Records } from '@/composables/records'
import { t } from '@/i18n'
import { saveLibraryAction } from '@/library'
import { newId, recordKey } from '@/new-records'
import ActionForm from './ActionForm.vue'
import ActionLinker from './ActionLinker.vue'
import ActionRow from './ActionRow.vue'
import AddMenu from './AddMenu.vue'

const props = defineProps<{
  records: Records<{ actions: Action[] }>; today: string; source: Parameters<typeof saveLibraryAction>[0]; actions: Action[]; addLabel: string
}>()
const adding = useForm<{ title: string; date: string }>()
const linking = ref(false)
const completed = computed(() => props.actions.filter((action) => action.completed).length)

function add(title: string, date: string) {
  const id = newId()
  const { source } = props
  return props.records.apply(() => saveLibraryAction(source, title, date, id), ({ actions }) => put(actions, { id, title, date, completed: false, ...source }))
}
</script>

<template>
  <Panel :title="t('action.plans')">
    <template #actions>
      <AddMenu
        :label="t('action.add')" :items="[
          { label: addLabel, icon: 'plus', run: () => adding.open({ title: '', date: today }) },
          { label: t('action.linkExisting'), icon: 'link', run: () => { linking = true } },
        ]"
      />
    </template>
    <TaskProgress :label="t('action.progress')" :completed="completed" :total="actions.length" />
    <RowList v-if="actions.length">
      <ActionRow v-for="action in actions" :key="recordKey('actions', action.id)" :action="action" hide-source show-date can-unlink :records="records" />
    </RowList>
    <EmptyState v-else size="sm" :title="t('action.nonePlanned')" />
    <ActionLinker
      v-model:open="linking" :records="records" :source="{ kind: source.kind, sourceId: source.kind === 'learning' ? source.resourceId : source.hobbyId }"
    />
    <ActionForm :form="adding" :title="addLabel" :save="add" />
  </Panel>
</template>

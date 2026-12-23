<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Action } from '@/api'
import { EmptyState } from '@/components/ui/empty-state'
import { Panel } from '@/components/ui/panel'
import { TaskProgress } from '@/components/ui/progress'
import { RowList } from '@/components/ui/row'
import { t } from '@/i18n'
import { saveLibraryAction } from '@/library'
import ActionForm from './ActionForm.vue'
import ActionLinker from './ActionLinker.vue'
import ActionRow from './ActionRow.vue'
import AddMenu from './AddMenu.vue'

const props = defineProps<{
  today: string; source: Parameters<typeof saveLibraryAction>[0]; actions: Action[]; addLabel: string
}>()
const emit = defineEmits<{ updated: [] }>()
const adding = ref(false)
const linking = ref(false)
const completed = computed(() => props.actions.filter((action) => action.completed).length)

async function add(title: string, date: string) {
  await saveLibraryAction(props.source, title, date)
  emit('updated')
}
</script>

<template>
  <Panel :title="t('action.plans')">
    <template #actions>
      <AddMenu
        :label="t('action.add')" :items="[
          { label: addLabel, icon: 'plus', run: () => { adding = true } },
          { label: t('action.linkExisting'), icon: 'link', run: () => { linking = true } },
        ]"
      />
    </template>
    <TaskProgress :label="t('action.progress')" :completed="completed" :total="actions.length" />
    <RowList v-if="actions.length">
      <ActionRow v-for="action in actions" :key="action.id" :action="action" hide-source show-date can-unlink @updated="emit('updated')" @deleted="emit('updated')" />
    </RowList>
    <EmptyState v-else size="sm" :title="t('action.nonePlanned')" />
    <ActionLinker
      v-model:open="linking" :source="{ kind: source.kind, sourceId: source.kind === 'learning' ? source.resourceId : source.hobbyId }" @updated="emit('updated')"
    />
    <ActionForm v-model:open="adding" :title="addLabel" :date="today" :save="add" />
  </Panel>
</template>

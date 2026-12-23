<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { actionLinkOptions, relinked, saveActionLink } from '@/api'
import type { Action, ActionLink } from '@/api'
import { toast } from '@/components/ui/toast'
import { put } from '@/composables/records'
import type { Records } from '@/composables/records'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import RecordPicker from './RecordPicker.vue'

const props = defineProps<{ records: Records<{ actions: Action[] }>; source: Exclude<ActionLink, { kind: 'temporary' }>; pendingOnly?: boolean }>()
const open = defineModel<boolean>('open', { required: true })
const options = ref<Awaited<ReturnType<typeof actionLinkOptions>>>()
const error = ref('')
const items = computed(() => options.value?.actions
  .filter((action) => !props.pendingOnly || !action.completed)
  .map((action) => ({ id: action.id, label: action.title, note: formatDate(action.date) })))

async function load() {
  options.value = undefined
  error.value = ''
  try {
    options.value = await actionLinkOptions()
  } catch (cause) {
    error.value = (cause as Error).message
  }
}
watch(open, (value) => { if (value) void load() })

function link(id: number) {
  const { source } = props
  const action = options.value!.actions.find((item) => item.id === id)!
  open.value = false
  toast(t('action.linked', { title: action.title }))
  void props.records.change(() => saveActionLink(id, source, { kind: 'temporary' }), ({ actions }) => put(actions, relinked(action, source)))
}
</script>

<!-- Gives a one-off to-do from the daily plan its place on this page. -->
<template>
  <RecordPicker :open="open" :title="t('action.linkExisting')" :items="items" :empty="t('action.nothingToLink')" :error="error" @pick="link" @close="open = false" @retry="load" />
</template>

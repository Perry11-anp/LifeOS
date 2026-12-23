<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { actionLinkOptions, saveActionLink } from '@/api'
import type { ActionLink } from '@/api'
import { toast } from '@/components/ui/toast'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import RecordPicker from './RecordPicker.vue'

const props = defineProps<{ source: Exclude<ActionLink, { kind: 'temporary' }>; pendingOnly?: boolean }>()
const emit = defineEmits<{ updated: [] }>()
const open = defineModel<boolean>('open', { required: true })
const options = ref<Awaited<ReturnType<typeof actionLinkOptions>>>()
const saving = ref(false)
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

async function link(id: number) {
  saving.value = true
  error.value = ''
  try {
    const action = await saveActionLink(id, props.source, { kind: 'temporary' })
    open.value = false
    emit('updated')
    toast(t('action.linked', { title: action.title }))
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    saving.value = false
  }
}
</script>

<!-- Gives a one-off to-do from the daily plan its place on this page. -->
<template>
  <RecordPicker :open="open" :title="t('action.linkExisting')" :items="items" :empty="t('action.nothingToLink')" :busy="saving" :error="error" @pick="link" @close="open = false" @retry="load" />
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { t } from '@/i18n'
import { Button } from '../button'
import { EmptyState } from '../empty-state'
import { Skeleton } from '../skeleton'

const props = defineProps<{ ready: boolean; error?: string }>()
const emit = defineEmits<{ retry: [] }>()

// Quick answers show no placeholder at all; one that did appear stays long enough to be seen as such.
const patience = 300
const shortest = 500
const state = ref<'waiting' | 'loading' | 'ready' | 'failed'>('waiting')
let timer = 0
let shownAt = 0

function start() {
  state.value = 'waiting'
  timer = window.setTimeout(() => {
    state.value = 'loading'
    shownAt = Date.now()
  }, patience)
}

watch(() => [props.ready, props.error] as const, ([ready, error]) => {
  window.clearTimeout(timer)
  const next = ready ? 'ready' : error ? 'failed' : undefined
  if (!next) start()
  else if (state.value === 'loading') timer = window.setTimeout(() => { state.value = next }, Math.max(0, shortest - (Date.now() - shownAt)))
  else state.value = next
}, { immediate: true })
onBeforeUnmount(() => window.clearTimeout(timer))
</script>

<!-- Content that has to be fetched first: placeholder, failure with a retry, or the content. Content already on the page
     stays there while it is fetched again. -->
<template>
  <slot v-if="state === 'ready'" />
  <EmptyState v-else-if="state === 'failed'" icon="alert" :title="error!" role="alert"><Button icon="repeat" @click="emit('retry')">{{ t('common.retry') }}</Button></EmptyState>
  <div v-else-if="state === 'loading'" role="status">
    <span class="sr-only">{{ t('common.loading') }}</span>
    <slot name="skeleton">
      <div class="grid gap-3"><Skeleton class="h-4 w-1/3" /><Skeleton v-for="row in 3" :key="row" class="h-7" /></div>
    </slot>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/i18n'
import { Button } from '../button'
import { EmptyState } from '../empty-state'
import { Skeleton } from '../skeleton'

defineProps<{ ready: boolean; error?: string }>()
const emit = defineEmits<{ retry: [] }>()
</script>

<!-- Content that has to be fetched first: placeholder, failure with a retry, or the content. The placeholder fades in
     after a moment, so quick answers never show it, and it makes way as soon as there is something to read. Content already
     on the page stays there while it is fetched again. -->
<template>
  <slot v-if="ready" />
  <EmptyState v-else-if="error" icon="alert" :title="error" role="alert"><Button icon="repeat" @click="emit('retry')">{{ t('common.retry') }}</Button></EmptyState>
  <div v-else class="animate-wait" role="status">
    <span class="sr-only">{{ t('common.loading') }}</span>
    <slot name="skeleton">
      <div class="grid gap-3"><Skeleton class="h-4 w-1/3" /><Skeleton v-for="row in 3" :key="row" class="h-7" /></div>
    </slot>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Dialog } from '@/components/ui/dialog'
import { EmptyState } from '@/components/ui/empty-state'
import { Icon } from '@/components/ui/icon'
import { Input } from '@/components/ui/input'
import { t } from '@/i18n'

export interface PickerItem {
  id: number
  label: string
  note?: string
}

const props = defineProps<{ open: boolean; title: string; items?: readonly PickerItem[]; empty: string; busy?: boolean; error?: string }>()
const emit = defineEmits<{ pick: [id: number]; close: []; retry: [] }>()
const search = ref('')
watch(() => props.open, () => { search.value = '' })
const found = computed(() => {
  const words = search.value.trim().toLocaleLowerCase()
  return props.items?.filter(({ label, note }) => `${label} ${note ?? ''}`.toLocaleLowerCase().includes(words)) ?? []
})
</script>

<!-- Picks one record that already exists, to link it or to move it here. One tap decides. -->
<template>
  <Dialog :open="open" :title="title" @close="busy || emit('close')">
    <AsyncContent :ready="Boolean(items)" :error="error" @retry="emit('retry')">
      <EmptyState v-if="!items?.length" icon="search" :title="empty" />
      <div v-else class="grid gap-2">
        <Input v-if="items.length > 6" v-model="search" type="search" :aria-label="t('common.search')" :placeholder="t('common.search')" />
        <p v-if="error" class="text-destructive" role="alert">{{ error }}</p>
        <ul class="-mx-1" :aria-busy="busy">
          <li v-for="item in found" :key="item.id">
            <button
              type="button" :disabled="busy" class="focus-ring flex min-h-(--control) w-full items-center gap-2 rounded-control px-1 py-1 text-left transition-colors hover:bg-accent active:bg-accent-pressed disabled:opacity-50"
              @click="emit('pick', item.id)"
            >
              <span class="grid min-w-0 flex-1"><span class="font-medium wrap-anywhere">{{ item.label }}</span><span v-if="item.note" class="text-caption text-muted-foreground">{{ item.note }}</span></span>
              <Icon name="chevronRight" class="text-faint-foreground" />
            </button>
          </li>
        </ul>
        <p v-if="!found.length" class="py-3 text-center text-muted-foreground">{{ t('picker.noMatch') }}</p>
      </div>
    </AsyncContent>
  </Dialog>
</template>

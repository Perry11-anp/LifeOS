<script setup lang="ts">
import { Input } from '@/components/ui/input'

defineOptions({ inheritAttrs: false })
const model = defineModel<string>({ required: true })
defineProps<{ disabled?: boolean }>()
</script>

<!-- An amount in yuan, typed as people write it: 1200 or 1200.50. -->
<template>
  <span class="relative block">
    <span class="pointer-events-none absolute inset-y-0 left-2 grid place-items-center text-faint-foreground" aria-hidden="true">¥</span>
    <Input v-bind="$attrs" v-model="model" inputmode="decimal" maxlength="13" autocomplete="off" placeholder="0" class="pl-4 tabular-nums" :disabled="disabled" />
  </span>
</template>

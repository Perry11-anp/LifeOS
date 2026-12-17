<script setup lang="ts">
import { ref, useId } from 'vue'
import RowMoreButton from './RowMoreButton.vue'

defineProps<{ label: string }>()
const open = ref(false)
const groupId = useId()
</script>

<!-- Icon actions for one list row. The default slot holds the optional actions, shown on hover or focus;
     the main slot holds an action that stays visible. Touch screens open the optional ones with the more button. -->
<template>
  <div class="row-actions">
    <div :id="groupId" class="row-actions-optional row-optional" :class="{ expanded: open }" role="group" :aria-label="label">
      <slot />
    </div>
    <div class="row-actions-main">
      <slot name="main" />
      <RowMoreButton :expanded="open" :label="label" :controls="groupId" @toggle="open = !open" />
    </div>
  </div>
</template>

<script setup lang="ts" generic="T extends string | number">
import { useId } from 'vue'

defineProps<{ label: string; options: readonly { value: T; label: string }[] }>()
const model = defineModel<T>({ required: true })
const name = useId()
</script>

<!-- A row of mutually exclusive choices. Native radios give arrow-key movement and form semantics;
     the checked one sits on a raised glass thumb. -->
<template>
  <div class="segmented-control" role="radiogroup" :aria-label="label">
    <label v-for="option in options" :key="option.value" class="segmented-option">
      <input v-model="model" class="segmented-input" type="radio" :name="name" :value="option.value" />
      <span :data-label="option.label">{{ option.label }}</span>
    </label>
  </div>
</template>

<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { Icon } from '../icon'
import type { IconName } from '../icon'
import { Tooltip } from '../tooltip'
import { cn } from '@/lib/utils'
import { buttonVariants } from './variants'
import type { ButtonVariant } from './variants'

withDefaults(defineProps<{
  icon: IconName
  /** Names the button for assistive technology and shows in its tooltip. */
  label: string
  /** What the tooltip says when the name is too long or repeats the row it stands in. */
  hint?: string
  shortcut?: string
  variant?: ButtonVariant
  size?: 'icon' | 'icon-lg'
  disabled?: boolean
  loading?: boolean
  class?: HTMLAttributes['class']
}>(), { variant: 'ghost', size: 'icon' })
</script>

<template>
  <Tooltip :text="hint ?? label" :shortcut="shortcut">
    <button type="button" :class="cn(buttonVariants({ variant, size }), $props.class)" :disabled="disabled || loading" :aria-label="label">
      <Icon v-if="loading" name="loader" class="animate-spin" />
      <Icon v-else :name="icon" lively />
    </button>
  </Tooltip>
</template>

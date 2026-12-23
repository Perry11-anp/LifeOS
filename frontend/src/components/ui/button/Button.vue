<script setup lang="ts">
import { computed } from 'vue'
import type { HTMLAttributes } from 'vue'
import { RouterLink } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import { Icon } from '../icon'
import type { IconName } from '../icon'
import { cn } from '@/lib/utils'
import { buttonVariants } from './variants'
import type { ButtonSize, ButtonVariant } from './variants'

const props = defineProps<{
  variant?: ButtonVariant
  size?: ButtonSize
  icon?: IconName
  iconEnd?: IconName
  /** A link that looks like a button: `to` opens a page, everything else is a button. */
  to?: RouteLocationRaw
  type?: 'button' | 'submit'
  disabled?: boolean
  /** Work started by this button is under way: it keeps its width and takes no second click. */
  loading?: boolean
  class?: HTMLAttributes['class']
}>()
const classes = computed(() => cn(buttonVariants({ variant: props.variant, size: props.size }), props.class))
</script>

<template>
  <RouterLink v-if="to" :to="to" :class="classes">
    <Icon v-if="icon" :name="icon" lively />
    <slot />
    <Icon v-if="iconEnd" :name="iconEnd" class="text-faint-foreground" />
  </RouterLink>
  <button v-else :type="type ?? 'button'" :class="classes" :disabled="disabled || loading" :aria-busy="loading || undefined">
    <Icon v-if="loading" name="loader" class="animate-spin" />
    <Icon v-else-if="icon" :name="icon" lively />
    <slot />
    <Icon v-if="iconEnd" :name="iconEnd" class="text-faint-foreground" />
  </button>
</template>

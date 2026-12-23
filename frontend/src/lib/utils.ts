import { clsx } from 'clsx'
import type { ClassValue } from 'clsx'
import { extendTailwindMerge } from 'tailwind-merge'

// The names theme.css adds to Tailwind's scales, so a later class replaces an earlier one of the same kind.
const merge = extendTailwindMerge({
  extend: {
    theme: {
      text: ['micro', 'caption', 'body', 'field', 'lead', 'heading', 'display', 'figure'],
      radius: ['control', 'popover', 'card', 'panel', 'row'],
      shadow: ['control', 'panel', 'card', 'popover', 'dialog'],
    },
  },
})

/** Joins class names; when two set the same property, the last one wins. */
export function cn(...classes: ClassValue[]) {
  return merge(clsx(classes))
}

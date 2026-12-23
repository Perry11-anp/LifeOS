import { cva } from 'class-variance-authority'
import type { VariantProps } from 'class-variance-authority'

/* Clear glass for ordinary actions, tinted glass for the one main action, no surface for the rest.
   Glass presses in under the finger; flat buttons answer with their fill. */
export const buttonVariants = cva(
  [
    'inline-flex shrink-0 items-center justify-center gap-1 rounded-full text-body font-medium whitespace-nowrap select-none',
    'focus-ring transition-[background-color,box-shadow,color,filter,scale] duration-(--duration-fast)',
    'disabled:cursor-not-allowed disabled:text-disabled-foreground disabled:shadow-none disabled:bg-none',
  ],
  {
    variants: {
      variant: {
        primary: 'glass-primary text-primary-foreground hover:not-disabled:brightness-108 active:not-disabled:scale-97 disabled:bg-disabled',
        secondary: 'glass text-foreground hover:not-disabled:glass-raised active:not-disabled:scale-97 disabled:bg-disabled',
        ghost: 'text-muted-foreground hover:not-disabled:bg-accent hover:not-disabled:text-foreground active:not-disabled:bg-accent-pressed',
        destructive: 'bg-destructive-fill text-inverse-foreground hover:not-disabled:bg-destructive-fill-hover active:not-disabled:scale-97 disabled:bg-disabled',
        'destructive-ghost': 'text-destructive hover:not-disabled:bg-destructive-soft active:not-disabled:bg-destructive-soft',
      },
      size: {
        sm: 'h-(--control-sm) px-2',
        md: 'h-(--control) px-3',
        lg: 'h-(--control-lg) px-4',
        icon: 'size-6 hit-area',
        'icon-lg': 'size-8',
      },
    },
    defaultVariants: { variant: 'secondary', size: 'md' },
  },
)

export type ButtonVariant = NonNullable<VariantProps<typeof buttonVariants>['variant']>
export type ButtonSize = NonNullable<VariantProps<typeof buttonVariants>['size']>

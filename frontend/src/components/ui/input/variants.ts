/* One look for everything that holds a value: text fields, selects and date pickers. */
export const controlClass = [
  'w-full min-w-0 rounded-control border border-border bg-field text-field text-foreground placeholder:text-faint-foreground',
  'transition-[border-color,outline-color] outline-3 outline-transparent outline-offset-0',
  'hover:not-disabled:border-border-strong',
  'focus:border-primary-ink focus:outline-primary-soft data-[state=open]:border-primary-ink data-[state=open]:outline-primary-soft',
  'aria-invalid:border-destructive aria-invalid:outline-destructive-soft',
  'disabled:cursor-not-allowed disabled:bg-disabled disabled:text-disabled-foreground',
].join(' ')

/* The value inside a capsule of its own, such as the date between ‹ and ›. */
export const plainControlClass = [
  'focus-ring rounded-full bg-transparent text-body font-medium text-foreground transition-colors',
  'hover:not-disabled:bg-accent data-[state=open]:bg-accent disabled:cursor-not-allowed disabled:text-disabled-foreground',
].join(' ')

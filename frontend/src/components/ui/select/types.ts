export interface SelectOption<T = unknown> {
  value: T
  label: string
  /** Options next to each other with the same group stand under one heading. */
  group?: string
  disabled?: boolean
}

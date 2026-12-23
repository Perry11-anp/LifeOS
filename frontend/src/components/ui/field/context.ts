import { inject, provide } from 'vue'
import type { ComputedRef, InjectionKey } from 'vue'

interface FieldContext {
  id: string
  describedBy: ComputedRef<string | undefined>
  invalid: ComputedRef<boolean>
  /** For controls that change without a native input event. */
  recheck: () => void
}

const key: InjectionKey<FieldContext> = Symbol('field')

export function provideField(context: FieldContext) {
  provide(key, context)
}

/** The Field around a control: gives it the id its label points to, its hint and its error. */
export function useField() {
  return inject(key, undefined)
}

import { ref, shallowRef } from 'vue'

export interface ConfirmOptions {
  title: string
  description?: string
  /** What goes along with it, shown as a list. */
  details?: string[]
  confirmLabel: string
  cancelLabel?: string
  destructive?: boolean
  /** Asks in a small popover next to this element. For one simple record; a deletion that takes others with it asks in a
      dialog. */
  anchor?: HTMLElement
  /** Runs while the question stays open, so a failure can be read and tried again in the same place. */
  action?: () => Promise<unknown>
}

export const request = shallowRef<ConfirmOptions & { resolve: (confirmed: boolean) => void }>()
export const isOpen = ref(false)

/** Asks before something that cannot be undone. Resolves to true after the action has succeeded. */
export function confirm(options: ConfirmOptions) {
  settle(false)
  return new Promise<boolean>((resolve) => {
    request.value = { ...options, resolve }
    isOpen.value = true
  })
}

export function settle(confirmed: boolean) {
  if (!isOpen.value) return
  isOpen.value = false
  request.value?.resolve(confirmed)
}

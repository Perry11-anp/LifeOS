import { shallowRef } from 'vue'

export interface Confirmation {
  title: string
  details: string[]
  action: string
  run: () => Promise<unknown>
}

// One confirmation at a time, shown by ConfirmDialog.vue in the app shell. It resolves true once `run` has
// succeeded and false when the reader cancels; a failure stays in the dialog with its message.
export const confirmation = shallowRef<Confirmation & { settle: (confirmed: boolean) => void }>()

export function confirmDanger(request: Confirmation) {
  confirmation.value?.settle(false)
  return new Promise<boolean>((settle) => { confirmation.value = { ...request, settle } })
}

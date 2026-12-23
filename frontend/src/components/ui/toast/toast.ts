import { createToastManager } from 'reka-ui'

export const toasts = createToastManager()

interface ToastOptions {
  /** One thing to do about it, usually taking it back. */
  action?: { label: string; run: () => void }
  error?: boolean
}

/** Says what just happened when the page itself does not show it. One at a time: a new one replaces the last. */
export function toast(title: string, { action, error }: ToastOptions = {}) {
  toasts.close()
  toasts.add({
    title,
    status: error ? 'error' : 'success',
    type: error ? 'foreground' : 'background',
    duration: action || error ? 6000 : 3000,
    actionProps: action && { label: action.label, altText: action.label, onClick: action.run },
  })
}

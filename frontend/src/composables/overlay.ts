import { onBeforeUnmount, watch } from 'vue'

// Everything open above the page, newest last. The back button (browser, Android) closes the newest one first.
const open: { close: () => void }[] = []

/** Registers a dialog, sheet, menu or popover for as long as `isOpen` is true. */
export function useOverlay(isOpen: () => boolean, close: () => void) {
  const overlay = { close }
  function remove() {
    const index = open.indexOf(overlay)
    if (index !== -1) open.splice(index, 1)
  }
  watch(isOpen, (value) => {
    remove()
    if (value) open.push(overlay)
  }, { immediate: true })
  onBeforeUnmount(remove)
}

/** Asks the newest overlay to close. Returns false when nothing is open. */
export function closeTopOverlay() {
  const top = open[open.length - 1]
  top?.close()
  return Boolean(top)
}

declare global {
  interface Window { lifeosBack?: () => boolean }
}
// The Android app asks this before its back button goes back or leaves.
window.lifeosBack = closeTopOverlay

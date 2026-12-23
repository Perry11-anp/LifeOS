import { nextTick } from 'vue'

/** Remembers what has the focus now. The returned function hands it back when an overlay has closed, or to the page when
    that control is gone, for example with the record that was just deleted. */
export function rememberFocus() {
  const opener = document.activeElement
  return (event: Event) => {
    event.preventDefault()
    void nextTick(() => {
      if (opener instanceof HTMLElement && opener.isConnected && opener !== document.body) opener.focus({ preventScroll: true })
      else if (document.activeElement === document.body) document.getElementById('main')?.focus({ preventScroll: true })
    })
  }
}

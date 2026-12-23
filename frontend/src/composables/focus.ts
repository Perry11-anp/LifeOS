import { nextTick } from 'vue'

/** Remembers what has the focus now. The returned function hands it back when an overlay has closed, or to the page when
    that control is gone, for example with the record that was just deleted. Focus that has already moved on, for example
    into a field the overlay led to, stays there. */
export function rememberFocus() {
  const opener = document.activeElement
  return (event: Event) => {
    event.preventDefault()
    const active = document.activeElement
    if (active && active !== document.body && !(event.target as Node).contains(active)) return
    void nextTick(() => {
      if (opener instanceof HTMLElement && opener.isConnected && opener !== document.body) opener.focus({ preventScroll: true })
      else if (document.activeElement === document.body) document.getElementById('main')?.focus({ preventScroll: true })
    })
  }
}

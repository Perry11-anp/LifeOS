let done = false

/** A refused form reports every invalid field in one go; the first one gets the focus. */
export function focusFirstInvalid(control: HTMLElement) {
  if (done) return
  done = true
  control.focus()
  setTimeout(() => { done = false })
}

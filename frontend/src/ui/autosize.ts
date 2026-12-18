import type { Directive } from 'vue'

// A text area grows with its text. Browsers with `field-sizing: content` do this in CSS; others measure here.
const sizedByCss = typeof CSS !== 'undefined' && CSS.supports('field-sizing', 'content')

function resize(element: HTMLTextAreaElement) {
  if (sizedByCss) return
  element.style.height = 'auto'
  element.style.height = `${element.scrollHeight}px`
}

export const vAutosize: Directive<HTMLTextAreaElement> = {
  mounted(element) {
    resize(element)
    element.addEventListener('input', () => resize(element))
  },
  updated: resize,
}

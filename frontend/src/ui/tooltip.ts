// One shared tooltip for every [data-tooltip] trigger (WCAG 1.4.13): it appears after a short hover or at once on
// keyboard focus, a hovered one stays while the pointer moves onto it, and Esc closes it before anything underneath.
// Tooltips sit above their trigger, below it when there is no room, or to the right with data-tooltip-side="right".
// A trigger inside a modal dialog would need the tooltip moved into the dialog, which no screen has yet.
const hoverDelay = 400
const leaveDelay = 120
const gap = 8

let tip: HTMLDivElement | undefined
let owner: HTMLElement | null = null // trigger whose tooltip is shown
let hovered = false // the shown tooltip opened from the pointer rather than keyboard focus
let pointed: HTMLElement | null = null // trigger under the pointer, its tooltip included
let muted: HTMLElement | null = null // trigger closed with Esc, until the pointer or focus leaves it
let timer = 0

function triggerOf(target: EventTarget | null) {
  return target instanceof Element ? target.closest<HTMLElement>('[data-tooltip]') : null
}

function later(action: () => void, delay: number) {
  window.clearTimeout(timer)
  timer = window.setTimeout(action, delay)
}

function hide() {
  window.clearTimeout(timer)
  owner = null
  if (tip) tip.hidden = true
}

function show(trigger: HTMLElement, byPointer: boolean) {
  window.clearTimeout(timer)
  const text = trigger.dataset.tooltip
  if (!text || !trigger.isConnected) return hide()
  if (!tip) {
    tip = document.createElement('div')
    tip.className = 'tooltip'
    tip.setAttribute('aria-hidden', 'true') // Each trigger already carries these words in its accessible name.
    document.body.append(tip)
  }
  owner = trigger
  hovered = byPointer
  tip.textContent = text
  tip.hidden = false
  // Only a hovered tooltip takes the pointer; one shown for keyboard focus never covers what the mouse aims at.
  tip.classList.toggle('tooltip-hoverable', byPointer)
  const box = trigger.getBoundingClientRect()
  const { width, height } = tip.getBoundingClientRect()
  const right = trigger.dataset.tooltipSide === 'right'
  const x = right ? box.right + gap : Math.min(Math.max(box.left + (box.width - width) / 2, gap), innerWidth - width - gap)
  const y = right ? box.top + (box.height - height) / 2 : box.top - gap - height >= 0 ? box.top - gap - height : box.bottom + gap
  tip.style.translate = `${Math.round(x)}px ${Math.round(y)}px`
}

function point(next: HTMLElement | null) {
  if (next === pointed) return
  pointed = next
  if (next !== muted) muted = null
  if (next && !muted) later(() => show(next, true), owner && hovered ? 0 : hoverDelay)
  else if (owner && hovered) later(hide, leaveDelay)
  else window.clearTimeout(timer)
}

export function installTooltips() {
  document.addEventListener('pointerover', (event) => {
    if (event.pointerType !== 'touch') point(tip?.contains(event.target as Node) ? owner : triggerOf(event.target))
  })
  document.addEventListener('pointerout', (event) => {
    if (!event.relatedTarget) point(null)
  })
  document.addEventListener('focusin', (event) => {
    const trigger = triggerOf(event.target)
    muted = null
    if (trigger?.matches(':focus-visible')) show(trigger, trigger === pointed)
    else if (owner && !hovered) hide()
  })
  document.addEventListener('focusout', (event) => {
    if (event.target === owner && !hovered) hide()
  })
  document.addEventListener('keydown', (event) => {
    if (!owner || event.key === 'Tab' || event.key === 'Shift') return
    if (event.key === 'Escape') {
      event.preventDefault()
      event.stopImmediatePropagation()
      muted = owner
    }
    hide()
  }, true)
  document.addEventListener('pointerdown', hide, true)
  const follow = () => owner && show(owner, hovered)
  window.addEventListener('scroll', follow, { capture: true, passive: true })
  window.addEventListener('resize', follow)
}

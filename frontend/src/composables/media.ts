import { ref } from 'vue'

function media(query: string) {
  const list = window.matchMedia(query)
  const matches = ref(list.matches)
  list.addEventListener('change', () => { matches.value = list.matches })
  return matches
}

/** Phone layout, the same width as `max-md:` in the styles. */
export const isPhone = media('(width < 768px)')
/** No room for a list and a record side by side, the same width as `max-lg:`. */
export const isCompact = media('(width < 1024px)')
/** Nothing can hover, so controls that appear on hover need another way in. */
export const isTouch = media('(hover: none)')
/** Room for the open sidebar beside the page. */
export const isWide = media('(min-width: 1280px)')

import { ref } from 'vue'

function media(query: string) {
  const list = window.matchMedia(query)
  const matches = ref(list.matches)
  list.addEventListener('change', () => { matches.value = list.matches })
  return matches
}

/** Phone layout, the same width as `max-md:` in the styles. */
export const isPhone = media('(width < 768px)')
/** Nothing can hover, so controls that appear on hover need another way in. */
export const isTouch = media('(hover: none)')

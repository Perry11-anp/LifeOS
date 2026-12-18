import { nextTick, ref } from 'vue'

// The app's one status region (DESIGN.md §5). A result such as a deletion replaces its text, which clears itself;
// the text is emptied first so the same message twice is announced twice.
export const toastMessage = ref('')
let timer: number | undefined

export async function announce(message: string) {
  window.clearTimeout(timer)
  toastMessage.value = ''
  await nextTick()
  toastMessage.value = message
  timer = window.setTimeout(() => { toastMessage.value = '' }, 5000)
}

/** Copies text. Some Android web views refuse the clipboard API, so the older way stands in for it. */
export async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    const holder = document.createElement('textarea')
    holder.value = text
    holder.readOnly = true
    holder.className = 'fixed top-0 opacity-0'
    document.body.append(holder)
    holder.select()
    try {
      return document.execCommand('copy')
    } finally {
      holder.remove()
    }
  }
}

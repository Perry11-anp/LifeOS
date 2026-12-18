import { onBeforeUnmount, reactive, ref, watch } from 'vue'
import type { Ref } from 'vue'
import type { JSONContent } from '@tiptap/core'
import { request } from '../api'
import { encodeImage } from '../library'
import { cloudMode, lifeosFetch } from '../transport'

export interface Page {
  key: string
  icon: string
  coverId: number | null
  body: JSONContent | null
}

export type PageSummary = Pick<Page, 'icon' | 'coverId'>
type PageChange = Partial<Omit<Page, 'key'>>

// Shared with the top bar: the open record's place in the breadcrumb and whether its changes are saved.
export const pageState = reactive({
  trail: null as null | { icon: string; title: string },
  saving: 'idle' as 'idle' | 'saving' | 'saved' | 'failed',
})

function savePage(key: string, change: PageChange) {
  return request<Page>(`/api/pages/${key}`, '保存失败，请检查网络后重试。', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(change),
  }, true)
}

export function readCollectionPages(collection: string) {
  return request<Record<string, PageSummary>>(`/api/pages?collection=${collection}`, '页面图标加载失败，请重试。')
}

export async function uploadPageImage(key: string, file: File) {
  return request<{ id: number; src: string }>(`/api/pages/${key}/images`, '图片上传失败，请重试。', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(await encodeImage(file)),
  }, true)
}

// Locally an image is read straight from its address. In the cloud a large response arrives in parts, so it is
// assembled by lifeosFetch and shown from a blob address, which the cloud's content policy allows.
const cloudImages = new Map<string, Promise<string>>()

export function imageAddress(src: string): Promise<string> {
  if (!cloudMode) return Promise.resolve(src)
  let address = cloudImages.get(src)
  if (!address) {
    address = lifeosFetch(src).then(async (response) => {
      if (!response.ok) throw new Error('图片加载失败。')
      return URL.createObjectURL(await response.blob())
    })
    address.catch(() => cloudImages.delete(src))
    cloudImages.set(src, address)
  }
  return address
}

/** A page's icon, cover and body. Body edits are saved 800ms after typing stops (longer in the cloud, where each
 * save stores the whole profile); a failed save keeps the text and tries again. */
export function usePage(key: Ref<string | null>) {
  const page = ref<Page>()
  const error = ref('')
  // Bodies waiting to be saved, by page, so a page left mid-save still gets its last text.
  const pending = new Map<string, JSONContent | null>()
  let timer: number | undefined
  let saving: Promise<void> | undefined

  async function load(current: string | null) {
    page.value = undefined
    error.value = ''
    if (!current) return
    try {
      const loaded = await request<Page>(`/api/pages/${current}`, '页面加载失败，请重试。')
      if (key.value === current) page.value = loaded
    } catch (cause) {
      if (key.value === current) error.value = (cause as Error).message
    }
  }

  async function change(update: PageChange) {
    if (!page.value) return
    const saved = await savePage(page.value.key, update)
    if (page.value?.key === saved.key) Object.assign(page.value, { icon: saved.icon, coverId: saved.coverId })
  }

  function flush() {
    window.clearTimeout(timer)
    const next = pending.entries().next().value
    if (saving || !next) return
    const [pageKey, body] = next
    pending.delete(pageKey)
    pageState.saving = 'saving'
    saving = savePage(pageKey, { body }).then(() => {
      pageState.saving = pending.size ? 'saving' : 'saved'
    }, () => {
      if (!pending.has(pageKey)) pending.set(pageKey, body)
      pageState.saving = 'failed'
      timer = window.setTimeout(flush, 5000)
    }).finally(() => {
      saving = undefined
      if (pending.size && pageState.saving !== 'failed') flush()
    })
  }

  function queueBody(body: JSONContent | null) {
    if (!page.value) return
    pending.set(page.value.key, body)
    window.clearTimeout(timer)
    timer = window.setTimeout(flush, cloudMode ? 2000 : 800)
  }

  function warnBeforeLeaving(event: BeforeUnloadEvent) {
    if (pending.size || saving) event.preventDefault()
  }

  watch(key, (current) => {
    flush()
    void load(current)
  }, { immediate: true })
  window.addEventListener('beforeunload', warnBeforeLeaving)
  onBeforeUnmount(() => {
    flush()
    window.removeEventListener('beforeunload', warnBeforeLeaving)
  })

  return { page, error, change, queueBody, reload: () => load(key.value) }
}

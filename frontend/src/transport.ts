import { t } from './i18n'

export const cloudMode = import.meta.env.VITE_LIFEOS_CLOUD === '1'
const androidBuild = /\bLifeOSAndroid\/([0-9.]+)\+(\d+)\b/.exec(navigator.userAgent)
export const androidApp = /\bLifeOSAndroid\//.test(navigator.userAgent)
export const androidVersion = androidBuild?.[1] ?? ''
export const androidVersionCode = Number(androidBuild?.[2] ?? 0)

const partSize = 2 * 1024 * 1024
const transferLimit = 65 * 1024 * 1024
const transferIdPattern = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/

async function authenticatedFetch(path: string, init?: RequestInit) {
  const response = await fetch(path, init)
  if (response.status === 401) window.dispatchEvent(new Event('lifeos:auth-expired'))
  return response
}

export async function lifeosFetch(path: string, init?: RequestInit): Promise<Response> {
  if (!cloudMode) return fetch(path, init)

  const content = init?.body
  const upload = content instanceof Blob ? content : typeof content === 'string' ? new Blob([content]) : undefined
  if (upload && upload.size > partSize) {
    if (upload.size > transferLimit) {
      return new Response(JSON.stringify({ error: t('failed.fileSize') }), { status: 413 })
    }
    const transferId = crypto.randomUUID()
    const parts = Math.ceil(upload.size / partSize)
    for (let index = 0; index < parts; index++) {
      const response = await authenticatedFetch(`/api/_transfers/${transferId}/${index}`, {
        method: 'PUT', body: upload.slice(index * partSize, (index + 1) * partSize), signal: init?.signal,
      })
      if (!response.ok) return response
    }
    const headers = new Headers(init?.headers)
    headers.set('X-LifeOS-Upload', `${transferId}/${parts}`)
    init = { ...init, headers, body: undefined }
  }

  const response = await authenticatedFetch(path, init)
  if (!response.ok || response.headers.get('X-LifeOS-Download') !== 'chunked') return response

  const manifest = await response.json() as { transferId: string; parts: number; mediaType: string; disposition?: string }
  if (!transferIdPattern.test(manifest.transferId) || !Number.isInteger(manifest.parts)
    || manifest.parts < 1 || manifest.parts > Math.ceil(transferLimit / partSize)) {
    throw new Error(t('failed.transfer'))
  }
  const chunks: Blob[] = []
  for (let index = 0; index < manifest.parts; index++) {
    const chunk = await authenticatedFetch(`/api/_transfers/${manifest.transferId}/${index}`, { signal: init?.signal })
    if (!chunk.ok) return chunk
    chunks.push(await chunk.blob())
  }
  void authenticatedFetch(`/api/_transfers/${manifest.transferId}/0`, { method: 'DELETE' }).catch(() => {
    // If the connection closes, the temporary download expires on the server.
  })
  const headers = new Headers({ 'Content-Type': manifest.mediaType })
  if (manifest.disposition) headers.set('Content-Disposition', manifest.disposition)
  return new Response(new Blob(chunks, { type: manifest.mediaType }), { status: response.status, headers })
}

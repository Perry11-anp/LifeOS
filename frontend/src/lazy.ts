import { defineAsyncComponent } from 'vue'
import type { Component } from 'vue'
import { toast } from '@/components/ui/toast'
import { t } from '@/i18n'

const loaders: (() => Promise<unknown>)[] = []

/** Code that is fetched when it is first needed, or earlier once the browser is idle. */
export function lazy<T>(load: () => Promise<T>) {
  loaders.push(load)
  return load
}

export function lazyComponent<T extends Component>(load: () => Promise<{ default: T }>) {
  return defineAsyncComponent({
    loader: lazy(load),
    onError(_error, _retry, fail) {
      codeMissing()
      fail()
    },
  })
}

/** After a new release the files an open page still asks for are gone. Reloading fetches the new ones, on the page that was
    asked for; when is up to the person. */
export function codeMissing(path?: string) {
  toast(t('shell.codeMissing'), {
    error: true,
    action: {
      label: t('shell.reload'),
      run: () => {
        if (path) window.history.replaceState(null, '', `#${path}`)
        window.location.reload()
      },
    },
  })
}

/** Fetches all of it once the browser is idle, so that the first use waits only for its data. */
export function preload() {
  const load = () => {
    // A load error shows up at the first use, as it would without preloading.
    for (const loader of loaders) void loader().catch(() => undefined)
  }
  if ('requestIdleCallback' in window) window.requestIdleCallback(load, { timeout: 3000 })
  else setTimeout(load, 1000)
}

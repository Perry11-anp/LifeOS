<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { Button } from '@/components/ui/button'
import { Facts } from '@/components/ui/facts'
import { Panel } from '@/components/ui/panel'
import { t } from '@/i18n'
import type { MessageKey } from '@/i18n'
import { androidVersion, androidVersionCode } from '@/transport'

// Updates the installed app: the Windows app given its version, the Android app otherwise. The pages themselves are
// the deployed ones whenever they are opened.
const props = defineProps<{ busy: boolean; windowsVersion?: string }>()

type State = 'idle' | 'checking' | 'current' | 'unpublished' | 'available' | 'opened' | 'downloading' | 'permission' | 'installing' | 'installed' | 'failed'
const state = ref<State>('idle')
const available = ref<{ version: string; downloadUrl?: string }>()
const notes = {
  checking: 'update.checking', current: 'update.current', unpublished: 'update.unpublished', available: 'update.available', opened: 'update.opened',
  downloading: 'update.downloading', permission: 'update.permission', installing: 'update.installing', installed: 'update.installed',
} as const satisfies Partial<Record<State, MessageKey>>
const note = computed(() => state.value in notes ? t(notes[state.value as keyof typeof notes]) : '')

const semanticVersion = /^\d+\.\d+\.\d+(?:-[\da-z.-]+)?$/i
const windowsUrl = /^https:\/\/github\.com\/[a-z0-9_.-]+\/[a-z0-9_.-]+\/releases\/download\/lifeos-windows-updates\/LifeOS-Windows-x64-([\d.]+)-Setup\.exe$/i

function readWindowsRelease(value: Record<string, unknown>): State {
  if (value.status === 'current' || value.status === 'unpublished') return value.status
  const { version, downloadUrl } = value
  if (value.status !== 'available' || typeof version !== 'string' || !/^\d+\.\d+\.\d+$/.test(version)
    || typeof downloadUrl !== 'string' || windowsUrl.exec(downloadUrl)?.[1] !== version) throw new Error()
  available.value = { version, downloadUrl }
  return 'available'
}

function readAndroidRelease({ version, versionCode }: Record<string, unknown>): State {
  if (typeof version !== 'string' || !semanticVersion.test(version)
    || typeof versionCode !== 'number' || !Number.isSafeInteger(versionCode) || versionCode < 1) throw new Error()
  if (versionCode <= androidVersionCode) return 'current'
  available.value = { version }
  return 'available'
}

async function check() {
  state.value = 'checking'
  available.value = undefined
  try {
    const response = await fetch(props.windowsVersion ? '/api/windows/update' : '/api/android/release', {
      cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(10_000),
    })
    const release: unknown = await response.json()
    if (!response.ok || typeof release !== 'object' || release === null) throw new Error()
    state.value = (props.windowsVersion ? readWindowsRelease : readAndroidRelease)(release as Record<string, unknown>)
  } catch {
    state.value = 'failed'
  }
}

function install() {
  if (available.value?.downloadUrl) {
    window.open(available.value.downloadUrl, '_blank', 'noopener,noreferrer')
    state.value = 'opened'
    return
  }
  const bridge = (window as Window & { LifeOSAndroidUpdate?: { install: () => void } }).LifeOSAndroidUpdate
  state.value = bridge ? 'downloading' : 'failed'
  bridge?.install()
}

// The Android app says how its download and installation go.
const androidStates: Record<string, State> = { downloading: 'downloading', permission: 'permission', ready: 'installing', current: 'installed', error: 'failed' }
function followAndroid(event: Event) {
  state.value = androidStates[(event as CustomEvent<string>).detail] ?? state.value
}
onMounted(() => window.addEventListener('lifeos:android-update-status', followAndroid))
onUnmounted(() => window.removeEventListener('lifeos:android-update-status', followAndroid))
</script>

<template>
  <Panel :title="t('update.title')">
    <Facts :items="[{ label: t('update.version'), value: windowsVersion || androidVersion || t('update.oldVersion') }, { label: t('update.newVersion'), value: available?.version }]" />
    <div class="flex flex-wrap items-center gap-2">
      <Button v-if="available && (state === 'available' || state === 'opened')" variant="primary" icon="download" :disabled="busy" @click="install">{{ t(windowsVersion ? 'update.download' : 'update.install') }}</Button>
      <Button v-else :loading="state === 'checking'" @click="check">{{ t('update.check') }}</Button>
    </div>
    <p class="text-muted-foreground empty:hidden" role="status">{{ note }}</p>
    <p v-if="state === 'failed'" class="text-destructive" role="alert">{{ t(windowsVersion ? 'update.windowsFailed' : 'update.androidFailed') }}</p>
  </Panel>
</template>

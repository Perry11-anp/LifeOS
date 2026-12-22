<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { androidVersion, androidVersionCode } from '../transport'

type AndroidRelease = { version: string; versionCode: number }
type WindowsUpdateState =
  | { kind: 'idle' | 'checking' | 'current' | 'error' | 'unpublished' }
  | { kind: 'available'; version: string; downloadUrl: string }
type AndroidUpdateState =
  | { kind: 'idle' | 'checking' | 'current' | 'error' | 'downloading' | 'permission' | 'installing' | 'installed' }
  | { kind: 'available'; release: AndroidRelease }

// Updates the installed app: the Windows app given its version, the Android app otherwise. The pages themselves are
// the deployed ones whenever they are opened.
const props = defineProps<{ refreshBlock: string; windowsVersion?: string }>()
const windowsState = ref<WindowsUpdateState>({ kind: 'idle' })
const androidState = ref<AndroidUpdateState>({ kind: 'idle' })
const windowsDownloadOpened = ref(false)
const semanticVersion = /^\d+\.\d+\.\d+(?:-[\da-z.-]+)?$/i
const checking = computed(() => windowsState.value.kind === 'checking' || androidState.value.kind === 'checking')
const availableVersion = computed(() => windowsState.value.kind === 'available' ? windowsState.value.version
  : androidState.value.kind === 'available' ? androidState.value.release.version : '')

function windowsUpdateState(value: unknown): WindowsUpdateState {
  if (typeof value !== 'object' || value === null || !('status' in value)) throw new Error()
  if (value.status === 'current' || value.status === 'unpublished') return { kind: value.status }
  if (value.status !== 'available' || !('version' in value) || typeof value.version !== 'string'
    || !/^\d+\.\d+\.\d+$/.test(value.version)
    || !('downloadUrl' in value) || typeof value.downloadUrl !== 'string') throw new Error()
  const url = /^https:\/\/github\.com\/[a-z0-9_.-]+\/[a-z0-9_.-]+\/releases\/download\/lifeos-windows-updates\/LifeOS-Windows-x64-([\d.]+)-Setup\.exe$/i
  if (url.exec(value.downloadUrl)?.[1] !== value.version) throw new Error()
  return { kind: 'available', version: value.version, downloadUrl: value.downloadUrl }
}

async function checkForUpdate() {
  if (checking.value) return
  if (props.windowsVersion) await checkWindowsUpdate()
  else await checkAndroidUpdate()
}

async function checkWindowsUpdate() {
  windowsState.value = { kind: 'checking' }
  windowsDownloadOpened.value = false
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 10_000)
  try {
    const response = await fetch('/api/windows/update', { cache: 'no-store', redirect: 'error', signal: controller.signal })
    if (!response.ok) throw new Error()
    windowsState.value = windowsUpdateState(await response.json())
  } catch {
    windowsState.value = { kind: 'error' }
  } finally {
    window.clearTimeout(timeout)
  }
}

async function checkAndroidUpdate() {
  androidState.value = { kind: 'checking' }
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 10_000)
  try {
    const response = await fetch('/api/android/release', {
      cache: 'no-store', redirect: 'error', signal: controller.signal,
    })
    if (!response.ok) throw new Error()
    const release: unknown = await response.json()
    if (typeof release !== 'object' || release === null
      || !('version' in release) || typeof release.version !== 'string' || !semanticVersion.test(release.version)
      || !('versionCode' in release) || typeof release.versionCode !== 'number'
      || !Number.isSafeInteger(release.versionCode) || release.versionCode < 1) {
      throw new Error()
    }
    androidState.value = release.versionCode > androidVersionCode
      ? { kind: 'available', release: { version: release.version, versionCode: release.versionCode } }
      : { kind: 'current' }
  } catch {
    androidState.value = { kind: 'error' }
  } finally {
    window.clearTimeout(timeout)
  }
}

function onAndroidUpdateStatus(event: Event) {
  const status = (event as CustomEvent<string>).detail
  if (status === 'downloading') androidState.value = { kind: 'downloading' }
  else if (status === 'permission') androidState.value = { kind: 'permission' }
  else if (status === 'ready') androidState.value = { kind: 'installing' }
  else if (status === 'current') androidState.value = { kind: 'installed' }
  else if (status === 'error') androidState.value = { kind: 'error' }
}

function installAndroidUpdate() {
  if (androidState.value.kind !== 'available' || props.refreshBlock) return
  const bridge = (window as Window & { LifeOSAndroidUpdate?: { install: () => void } }).LifeOSAndroidUpdate
  if (!bridge) {
    androidState.value = { kind: 'error' }
    return
  }
  androidState.value = { kind: 'downloading' }
  bridge.install()
}

function downloadWindowsUpdate() {
  if (windowsState.value.kind !== 'available' || props.refreshBlock) return
  window.open(windowsState.value.downloadUrl, '_blank', 'noopener,noreferrer')
  windowsDownloadOpened.value = true
}

onMounted(() => window.addEventListener('lifeos:android-update-status', onAndroidUpdateStatus))
onUnmounted(() => window.removeEventListener('lifeos:android-update-status', onAndroidUpdateStatus))
</script>

<template>
  <section class="panel planning-panel" aria-labelledby="app-update-title">
    <h2 id="app-update-title">应用更新</h2>
    <dl class="app-update-versions">
      <dt>当前版本</dt>
      <dd>{{ windowsVersion || androidVersion || '旧版本' }}</dd>
      <template v-if="availableVersion">
        <dt>可用版本</dt>
        <dd>{{ availableVersion }}</dd>
      </template>
    </dl>
    <div class="planning-actions">
      <button type="button" class="secondary-button" :disabled="checking" @click="checkForUpdate">
        检查更新
      </button>
      <button
        v-if="windowsState.kind === 'available'" type="button" class="primary-button"
        :disabled="Boolean(refreshBlock)" :aria-describedby="refreshBlock ? 'app-update-block' : undefined"
        @click="downloadWindowsUpdate"
      >下载 Windows 更新</button>
      <button
        v-if="androidState.kind === 'available'" type="button" class="primary-button"
        :disabled="Boolean(refreshBlock)" :aria-describedby="refreshBlock ? 'app-update-block' : undefined"
        @click="installAndroidUpdate"
      >下载并安装 APK</button>
    </div>
    <div role="status" class="app-update-feedback planning-meta">
      <p v-if="windowsState.kind === 'checking'">正在检查更新…</p>
      <p v-else-if="windowsState.kind === 'current'">当前已是最新版本。</p>
      <p v-else-if="windowsState.kind === 'unpublished'">还没有发布可下载的 Windows 版本。</p>
      <p v-else-if="windowsState.kind === 'available'">发现 Windows 新版本。</p>
      <p v-if="windowsDownloadOpened">请在浏览器下载列表中打开安装包，按提示覆盖安装。私有发布需要登录有访问权的 GitHub 账号。</p>
      <p v-if="androidState.kind === 'checking'">正在检查 Android App 更新…</p>
      <p v-else-if="androidState.kind === 'current'">Android App 已是最新版本。</p>
      <p v-else-if="androidState.kind === 'available'">发现 Android App 新版本。</p>
      <p v-else-if="androidState.kind === 'downloading'">正在下载 Android 安装包…</p>
      <p v-else-if="androidState.kind === 'permission'">请允许 LifeOS 安装应用，然后返回继续。</p>
      <p v-else-if="androidState.kind === 'installing'">正在打开 Android 系统安装确认…</p>
      <p v-else-if="androidState.kind === 'installed'">Android App 更新完成。</p>
      <p v-if="availableVersion && refreshBlock" id="app-update-block">{{ refreshBlock }}</p>
    </div>
    <p v-if="windowsState.kind === 'error'" class="error-message app-update-error" role="alert">
      无法检查更新，请重试。
    </p>
    <p v-if="androidState.kind === 'error'" class="error-message app-update-error" role="alert">
      无法获取或安装 Android 更新，请检查网络与安装权限后重试。
    </p>
  </section>
</template>

<style scoped>
.app-update-versions {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: var(--space-1) var(--space-3);
  margin-block: var(--space-3);
  font-size: var(--text-body);
  font-variant-numeric: tabular-nums;
}

.app-update-versions dt {
  color: var(--muted);
}

.app-update-feedback p,
.app-update-error {
  margin-top: var(--space-2);
}
</style>

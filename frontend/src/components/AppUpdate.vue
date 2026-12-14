<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { androidApp, androidVersion, androidVersionCode } from '../transport'

type Build = typeof __LIFEOS_BUILD__
type AndroidRelease = { version: string; versionCode: number }
type UpdateState =
  | { kind: 'idle' | 'checking' | 'current' | 'error' | 'refreshing' | 'unpublished' }
  | { kind: 'available'; build: Build }
  | { kind: 'windows-available'; version: string; downloadUrl: string }
type AndroidUpdateState =
  | { kind: 'idle' | 'checking' | 'current' | 'error' | 'downloading' | 'permission' | 'installing' | 'installed' }
  | { kind: 'available'; release: AndroidRelease }

const props = defineProps<{ refreshBlock: string; windowsVersion?: string }>()
const state = ref<UpdateState>({ kind: 'idle' })
const androidState = ref<AndroidUpdateState>({ kind: 'idle' })
const windowsDownloadOpened = ref(false)
const currentBuild = __LIFEOS_BUILD__
const buildId = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i
const semanticVersion = /^\d+\.\d+\.\d+(?:-[\da-z.-]+)?$/i
const checking = computed(() => state.value.kind === 'checking' || state.value.kind === 'refreshing'
  || androidState.value.kind === 'checking')

function isBuild(value: unknown): value is Build {
  return typeof value === 'object' && value !== null
    && 'id' in value && typeof value.id === 'string' && buildId.test(value.id)
    && 'version' in value && typeof value.version === 'string' && semanticVersion.test(value.version)
    && 'builtAt' in value && typeof value.builtAt === 'string' && Number.isFinite(Date.parse(value.builtAt))
}

function windowsUpdateState(value: unknown): UpdateState {
  if (typeof value !== 'object' || value === null || !('status' in value)) throw new Error()
  if (value.status === 'current' || value.status === 'unpublished') return { kind: value.status }
  if (value.status !== 'available' || !('version' in value) || typeof value.version !== 'string'
    || !/^\d+\.\d+\.\d+$/.test(value.version)
    || !('downloadUrl' in value) || typeof value.downloadUrl !== 'string') throw new Error()
  const url = /^https:\/\/github\.com\/[a-z0-9_.-]+\/[a-z0-9_.-]+\/releases\/download\/lifeos-windows-updates\/LifeOS-Windows-x64-([\d.]+)-Setup\.exe$/i
  if (url.exec(value.downloadUrl)?.[1] !== value.version) throw new Error()
  return { kind: 'windows-available', version: value.version, downloadUrl: value.downloadUrl }
}

async function checkForUpdate() {
  if (checking.value) return
  state.value = { kind: 'checking' }
  windowsDownloadOpened.value = false
  const androidCheck = androidApp && !__LIFEOS_PUBLIC__ ? checkAndroidUpdate() : Promise.resolve()
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 10_000)
  try {
    const endpoint = props.windowsVersion ? '/api/windows/update' : '/version.json'
    const response = await fetch(endpoint, { cache: 'no-store', redirect: 'error', signal: controller.signal })
    if (!response.ok) throw new Error()

    const payload: unknown = await response.json()
    if (props.windowsVersion) {
      state.value = windowsUpdateState(payload)
    } else {
      if (!isBuild(payload)) throw new Error()
      state.value = payload.id === currentBuild.id ? { kind: 'current' } : { kind: 'available', build: payload }
    }
  } catch {
    state.value = { kind: 'error' }
  } finally {
    window.clearTimeout(timeout)
  }
  await androidCheck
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

function applyUpdate() {
  if (state.value.kind !== 'available' || props.refreshBlock) return
  state.value = { kind: 'refreshing' }
  window.location.reload()
}

function downloadWindowsUpdate() {
  if (state.value.kind !== 'windows-available' || props.refreshBlock) return
  window.open(state.value.downloadUrl, '_blank', 'noopener,noreferrer')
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
      <dd>{{ windowsVersion || currentBuild.version }}</dd>
      <template v-if="state.kind === 'available' || state.kind === 'windows-available'">
        <dt>可用版本</dt>
        <dd>{{ state.kind === 'available' ? state.build.version : state.version }}</dd>
      </template>
      <template v-if="androidApp">
        <dt>Android App</dt>
        <dd>{{ androidVersion || '旧版本' }}</dd>
        <template v-if="androidState.kind === 'available'">
          <dt>可用版本</dt>
          <dd>{{ androidState.release.version }}</dd>
        </template>
      </template>
    </dl>
    <div class="planning-actions">
      <button type="button" class="secondary-button" :disabled="checking" @click="checkForUpdate">
        检查更新
      </button>
      <button
        v-if="state.kind === 'available'" type="button" class="primary-button" :disabled="Boolean(refreshBlock)"
        :aria-describedby="refreshBlock ? 'app-update-block' : undefined" @click="applyUpdate"
      >更新并刷新</button>
      <button
        v-if="state.kind === 'windows-available'" type="button" class="primary-button"
        :disabled="Boolean(refreshBlock)" :aria-describedby="refreshBlock ? 'app-update-block' : undefined"
        @click="downloadWindowsUpdate"
      >下载 Windows 更新</button>
      <button
        v-if="androidApp && androidState.kind === 'available'" type="button" class="primary-button"
        :disabled="Boolean(refreshBlock)" :aria-describedby="refreshBlock ? 'android-update-block' : undefined"
        @click="installAndroidUpdate"
      >下载并安装 APK</button>
    </div>
    <div role="status" class="app-update-feedback planning-meta">
      <p v-if="state.kind === 'checking'">正在检查更新…</p>
      <p v-else-if="state.kind === 'current'">当前已是最新版本。</p>
      <p v-else-if="state.kind === 'available'">发现可用版本。</p>
      <p v-else-if="state.kind === 'unpublished'">还没有发布可下载的 Windows 版本。</p>
      <p v-else-if="state.kind === 'windows-available'">发现 Windows 新版本。</p>
      <p v-else-if="state.kind === 'refreshing'">正在加载已发布版本…</p>
      <p v-if="windowsDownloadOpened">请在浏览器下载列表中打开安装包，按提示覆盖安装。私有发布需要登录有访问权的 GitHub 账号。</p>
      <p v-if="(state.kind === 'available' || state.kind === 'windows-available') && refreshBlock" id="app-update-block">
        {{ refreshBlock }}
      </p>
      <p v-if="androidState.kind === 'checking'">正在检查 Android App 更新…</p>
      <p v-else-if="androidState.kind === 'current'">Android App 已是最新版本。</p>
      <p v-else-if="androidState.kind === 'available'">发现 Android App 新版本。</p>
      <p v-else-if="androidState.kind === 'downloading'">正在下载 Android 安装包…</p>
      <p v-else-if="androidState.kind === 'permission'">请允许 LifeOS 安装应用，然后返回继续。</p>
      <p v-else-if="androidState.kind === 'installing'">正在打开 Android 系统安装确认…</p>
      <p v-else-if="androidState.kind === 'installed'">Android App 更新完成。</p>
      <p v-if="androidState.kind === 'available' && refreshBlock" id="android-update-block">{{ refreshBlock }}</p>
    </div>
    <p v-if="state.kind === 'error'" class="error-message app-update-error" role="alert">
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

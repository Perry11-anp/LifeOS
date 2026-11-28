<script setup lang="ts">
import { ref } from 'vue'

type Build = typeof __LIFEOS_BUILD__
type UpdateState =
  | { kind: 'idle' | 'checking' | 'current' | 'error' | 'refreshing' }
  | { kind: 'available'; build: Build }

const props = defineProps<{ refreshBlock: string }>()
const state = ref<UpdateState>({ kind: 'idle' })
const currentBuild = __LIFEOS_BUILD__
const dateFormat = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'short', timeStyle: 'short', hourCycle: 'h23' })
const buildId = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i

function isBuild(value: unknown): value is Build {
  return typeof value === 'object' && value !== null
    && 'id' in value && typeof value.id === 'string' && buildId.test(value.id)
    && 'builtAt' in value && typeof value.builtAt === 'string' && Number.isFinite(Date.parse(value.builtAt))
}

function formatBuild(build: Build) {
  return `${dateFormat.format(new Date(build.builtAt))} · ${build.id.slice(0, 8)}`
}

async function checkForUpdate() {
  if (state.value.kind === 'checking' || state.value.kind === 'refreshing') return
  state.value = { kind: 'checking' }
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 10_000)
  try {
    const response = await fetch('/version.json', { cache: 'no-store', redirect: 'error', signal: controller.signal })
    if (!response.ok) throw new Error()

    const build: unknown = await response.json()
    if (!isBuild(build)) throw new Error()
    state.value = build.id === currentBuild.id ? { kind: 'current' } : { kind: 'available', build }
  } catch {
    state.value = { kind: 'error' }
  } finally {
    window.clearTimeout(timeout)
  }
}

function applyUpdate() {
  if (state.value.kind !== 'available' || props.refreshBlock) return
  state.value = { kind: 'refreshing' }
  window.location.reload()
}
</script>

<template>
  <section class="panel planning-panel" aria-labelledby="app-update-title">
    <h2 id="app-update-title">应用更新</h2>
    <dl class="app-update-versions">
      <dt>当前版本</dt>
      <dd>{{ formatBuild(currentBuild) }}</dd>
      <template v-if="state.kind === 'available'">
        <dt>可用版本</dt>
        <dd>{{ formatBuild(state.build) }}</dd>
      </template>
    </dl>
    <div class="planning-actions">
      <button type="button" class="secondary-button" :disabled="state.kind === 'checking' || state.kind === 'refreshing'" @click="checkForUpdate">
        检查更新
      </button>
      <button
        v-if="state.kind === 'available'" type="button" class="primary-button" :disabled="Boolean(refreshBlock)"
        :aria-describedby="refreshBlock ? 'app-update-block' : undefined" @click="applyUpdate"
      >更新并刷新</button>
    </div>
    <div role="status" class="app-update-feedback planning-meta">
      <p v-if="state.kind === 'checking'">正在检查更新…</p>
      <p v-else-if="state.kind === 'current'">当前已是最新版本。</p>
      <p v-else-if="state.kind === 'available'">发现可用版本。</p>
      <p v-else-if="state.kind === 'refreshing'">正在加载已发布版本…</p>
      <p v-if="state.kind === 'available' && refreshBlock" id="app-update-block">{{ refreshBlock }}</p>
    </div>
    <p v-if="state.kind === 'error'" class="error-message app-update-error" role="alert">无法检查更新，请重试。</p>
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

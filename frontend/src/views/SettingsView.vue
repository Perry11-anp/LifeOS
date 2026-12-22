<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import AppUpdate from '../components/AppUpdate.vue'
import SegmentedControl from '../components/SegmentedControl.vue'
import {
  notifyDataReplaced, previewBackup, readSettings, resetAllData, resetConfirmation, restoreBackup, saveSettings, summaryModules,
} from '../settings'
import type { SummaryModule } from '../settings'
import { accent, accentOptions, setAccent, setThemePreference, themeOptions, themePreference } from '../theme'
import { androidApp, cloudMode, lifeosFetch } from '../transport'

const summaries = ref<SummaryModule[]>()
const savedSummaries = ref<SummaryModule[]>([])
const loading = ref(true)
const saving = ref(false)
const settingsError = ref('')
const settingsNotice = ref('')

const picker = ref<HTMLInputElement>()
const selectedFile = ref<File>()
const preview = ref<Awaited<ReturnType<typeof previewBackup>>>()
const operation = ref<'export' | 'preview' | 'restore' | 'reset'>()
const backupError = ref('')
const backupNotice = ref('')
const exportTime = computed(() => preview.value && new Date(preview.value.exportedAt).toLocaleString('zh-CN'))
const backupOperation = computed(() => operation.value === 'reset' ? undefined : operation.value)
const replacingData = computed(() => operation.value === 'restore' || operation.value === 'reset')
const accentName = computed(() => accentOptions.find((option) => option.value === accent.value)?.label)

const resetOpen = ref(false)
const resetText = ref('')
const resetError = ref('')
const resetNotice = ref('')
const resetButton = ref<HTMLButtonElement>()
const resetInput = ref<HTMLInputElement>()
const resetBusy = computed(() => loading.value || saving.value || !!operation.value)
const canReset = computed(() => !resetBusy.value && resetText.value === resetConfirmation)
// The web pages are always the deployed version; only the Android and Windows apps have updates to install.
const androidUpdate = androidApp && !__LIFEOS_PUBLIC__
const windowsVersion = ref<string>()
const summariesChanged = computed(() => summaries.value && (
  summaries.value.length !== savedSummaries.value.length
  || summaries.value.some((module) => !savedSummaries.value.includes(module))
))
const refreshBlock = computed(() => {
  if (resetBusy.value) return '请等待当前操作完成。'
  if (resetOpen.value || selectedFile.value) return '请先完成或取消当前的数据操作。'
  if (summariesChanged.value) return '请先保存首页摘要设置。'
  return ''
})

function showSavedSettings(homeSummaries: SummaryModule[]) {
  summaries.value = homeSummaries
  savedSummaries.value = [...homeSummaries]
}

async function loadSettings() {
  loading.value = true
  settingsError.value = ''
  try {
    showSavedSettings((await readSettings()).homeSummaries)
  } catch (error) {
    settingsError.value = (error as Error).message
  } finally {
    loading.value = false
  }
}

async function submitSettings() {
  if (!summaries.value || saving.value || replacingData.value) return
  saving.value = true
  settingsError.value = ''
  settingsNotice.value = ''
  try {
    showSavedSettings((await saveSettings(summaries.value)).homeSummaries)
    settingsNotice.value = '已保存首页摘要设置。'
  } catch (error) {
    settingsError.value = (error as Error).message
  } finally {
    saving.value = false
  }
}

async function downloadBackup() {
  if (operation.value) return
  operation.value = 'export'
  backupError.value = ''
  backupNotice.value = ''
  try {
    if (cloudMode && androidApp) {
      const session = await lifeosFetch('/api/health')
      if (!session.ok) throw new Error('无法验证当前设备的访问权限，请重试。')
      const link = document.createElement('a')
      link.href = '/api/backup?native=1'
      link.click()
      return
    }
    const response = await lifeosFetch('/api/backup')
    if (!response.ok) {
      const payload = await response.json() as { error?: string }
      throw new Error(payload.error ?? '备份导出失败，请重试。')
    }
    const filename = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1] ?? 'LifeOS.lifeos'
    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 30_000)
    backupNotice.value = '已生成备份。请在浏览器下载列表中查看。'
  } catch (error) {
    backupError.value = (error as Error).message
  } finally {
    operation.value = undefined
  }
}

async function chooseBackup(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file || operation.value) return
  selectedFile.value = file
  preview.value = undefined
  backupNotice.value = ''
  backupError.value = ''
  operation.value = 'preview'
  try {
    preview.value = await previewBackup(file)
  } catch (error) {
    backupError.value = (error as Error).message
    clearSelection()
  } finally {
    operation.value = undefined
  }
}

function clearSelection() {
  selectedFile.value = undefined
  preview.value = undefined
  if (picker.value) picker.value.value = ''
}

function cancelRestore() {
  clearSelection()
  backupError.value = ''
  backupNotice.value = '已取消恢复。'
}

async function confirmRestore() {
  if (operation.value || saving.value || !selectedFile.value || !preview.value) return
  operation.value = 'restore'
  backupError.value = ''
  backupNotice.value = ''
  try {
    await restoreBackup(selectedFile.value, preview.value.confirmation)
    clearSelection()
    clearResetForm()
    resetNotice.value = ''
    settingsNotice.value = ''
    await loadSettings()
    backupNotice.value = '备份已恢复。'
    notifyDataReplaced()
  } catch (error) {
    backupError.value = (error as Error).message
  } finally {
    operation.value = undefined
  }
}

async function openReset() {
  if (resetBusy.value) return
  resetOpen.value = true
  resetNotice.value = ''
  await nextTick()
  resetInput.value?.focus()
}

function clearResetForm() {
  resetOpen.value = false
  resetText.value = ''
  resetError.value = ''
}

async function cancelReset() {
  clearResetForm()
  await nextTick()
  resetButton.value?.focus()
}

async function confirmReset() {
  if (!resetOpen.value || !canReset.value) return
  operation.value = 'reset'
  resetError.value = ''
  try {
    showSavedSettings((await resetAllData(resetText.value)).homeSummaries)
    settingsError.value = ''
    settingsNotice.value = ''
    backupError.value = ''
    backupNotice.value = ''
    clearSelection()
    clearResetForm()
    resetNotice.value = '所有信息已重置。'
    notifyDataReplaced()
  } catch (error) {
    resetError.value = (error as Error).message
  } finally {
    operation.value = undefined
  }
}

async function loadWindowsVersion() {
  if (!import.meta.env.PROD || cloudMode || window.location.hostname !== '127.0.0.1') return
  try {
    const response = await fetch('/api/health', { cache: 'no-store', redirect: 'error' })
    if (!response.ok) return
    const health = await response.json()
    if (typeof health.windowsVersion === 'string') windowsVersion.value = health.windowsVersion
  } catch {
    // The other settings can still be used if the update information is unavailable.
  }
}

onMounted(loadSettings)
onMounted(loadWindowsVersion)
</script>

<template>
  <header class="page-header"><h1>数据与设置</h1></header>
  <div class="planning-view">
    <AppUpdate v-if="androidUpdate || windowsVersion" :refresh-block="refreshBlock" :windows-version="windowsVersion" />

    <section class="panel planning-panel" aria-labelledby="appearance-heading">
      <h2 id="appearance-heading">外观</h2>
      <p class="planning-meta">跟随系统时随设备的浅色或深色设置切换。外观和主题色只保存在当前浏览器或桌面应用中。</p>
      <SegmentedControl
        class="appearance-control" label="外观模式" :options="themeOptions"
        :model-value="themePreference" @update:model-value="setThemePreference"
      />
      <p id="accent-label" class="accent-label">主题色<span aria-hidden="true">{{ accentName }}</span></p>
      <div class="accent-swatches" role="radiogroup" aria-labelledby="accent-label">
        <label v-for="option in accentOptions" :key="option.value" class="accent-swatch" :data-accent="option.value">
          <input
            class="accent-input" type="radio" name="accent" :value="option.value" :aria-label="option.label"
            :checked="accent === option.value" @change="setAccent(option.value)"
          />
        </label>
      </div>
    </section>

    <section class="panel planning-panel" aria-label="首页摘要设置">
      <h2>首页摘要设置</h2>
      <p v-if="loading" role="status" class="loading">正在读取设置…</p>
      <form v-else-if="summaries" class="planning-form" @submit.prevent="submitSettings">
        <label v-for="module in summaryModules" :key="module.name" class="planning-check">
          <input v-model="summaries" type="checkbox" :value="module.name" :disabled="saving || replacingData" />
          {{ module.label }}
        </label>
        <div class="planning-actions planning-wide">
          <button class="primary-button" type="submit" :disabled="saving || replacingData">保存首页摘要设置</button>
          <p v-if="settingsNotice" class="planning-meta" role="status">{{ settingsNotice }}</p>
        </div>
      </form>
      <p v-if="settingsError" class="error-message" role="alert">{{ settingsError }}</p>
      <button
        v-if="settingsError && !summaries" class="secondary-button" type="button" :disabled="replacingData" @click="loadSettings"
      >重新加载</button>
    </section>

    <section class="panel planning-panel" aria-label="备份与恢复">
      <h2>备份与恢复</h2>
      <div class="planning-subsection">
        <h3>导出备份</h3>
        <p class="planning-meta">将本机记录、关联、图片和设置保存为一个备份文件。</p>
        <button type="button" class="primary-button backup-control" :disabled="!!operation" @click="downloadBackup">导出完整备份</button>
      </div>
      <div class="planning-subsection">
        <h3>从备份恢复</h3>
        <label class="backup-picker">
          选择本地备份
          <input ref="picker" type="file" accept=".lifeos" :disabled="!!operation" @change="chooseBackup" />
        </label>
        <div v-if="preview" class="planning-month" role="group" aria-label="确认替换当前数据">
          <h4>确认替换当前数据</h4>
          <dl class="planning-facts">
            <dt>文件</dt><dd>{{ selectedFile?.name }}</dd>
            <dt>导出时间</dt><dd><time :datetime="preview.exportedAt">{{ exportTime }}</time></dd>
            <dt>备份格式</dt><dd>{{ preview.formatVersion }}</dd>
          </dl>
          <p>确认后，备份会替换当前保存的全部记录和设置。</p>
          <div class="planning-actions backup-control">
            <button type="button" class="primary-button" :disabled="!!operation || saving" @click="confirmRestore">确认替换</button>
            <button type="button" class="secondary-button" :disabled="!!operation" @click="cancelRestore">取消恢复</button>
          </div>
        </div>
        <p v-if="backupOperation" class="planning-meta backup-control" role="status">
          正在{{ backupOperation === 'restore' ? '恢复' : backupOperation === 'preview' ? '验证' : '导出' }}备份…
        </p>
        <p v-if="backupError" class="error-message backup-control" role="alert">{{ backupError }}</p>
        <p v-if="backupNotice" class="planning-meta backup-control" role="status">{{ backupNotice }}</p>
      </div>
    </section>

    <slot name="device-authorization" />

    <section class="panel planning-panel" aria-labelledby="reset-heading">
      <h2 id="reset-heading">{{ resetConfirmation }}</h2>
      <button
        v-if="!resetOpen" ref="resetButton" type="button" class="danger-button reset-control" :disabled="resetBusy" @click="openReset"
      >{{ resetConfirmation }}</button>
      <form
        v-else aria-label="确认重置所有信息" class="planning-form reset-control" @submit.prevent="confirmReset"
      >
        <p class="reset-warning planning-wide" role="alert">
          此操作不可撤销。确认后会删除此设备 LifeOS 中的全部记录、关联和图片，并将应用设置恢复为默认值。已导出到文件的备份可以继续使用。
        </p>
        <p id="reset-instruction" class="planning-meta planning-wide">请输入「{{ resetConfirmation }}」</p>
        <label class="planning-wide">
          输入确认文字
          <input
            ref="resetInput" v-model="resetText" aria-describedby="reset-instruction"
            maxlength="64" autocomplete="off" :disabled="operation === 'reset'"
          />
        </label>
        <div class="planning-actions planning-wide">
          <button type="button" class="secondary-button" :disabled="operation === 'reset'" @click="cancelReset">取消重置</button>
          <button type="submit" class="danger-button" :disabled="!canReset">确认重置</button>
          <p v-if="operation === 'reset'" class="planning-meta" role="status">正在重置所有信息…</p>
        </div>
        <p v-if="resetError" class="error-message planning-wide" role="alert">{{ resetError }}</p>
      </form>
      <p v-if="resetNotice" class="planning-meta reset-control" role="status">{{ resetNotice }}</p>
    </section>
  </div>
</template>

<style scoped>
.appearance-control {
  margin-top: var(--space-4);
}

.accent-label {
  display: flex;
  gap: var(--space-2);
  margin-top: var(--space-5);
  color: var(--muted);
  font-size: var(--text-caption);
  font-weight: 500;
}

.accent-label > span {
  color: var(--ink);
}

/* The discs, not their larger hit areas, line up with the label. */
.accent-swatches {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-top: var(--space-2);
  margin-inline-start: -4px;
}

/* Each swatch carries its preset's data-accent, so --accent here is that preset's fill in the current appearance.
   The chosen one is ringed in its own colour, set off from the disc by a gap of panel. */
.accent-swatch {
  position: relative;
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.accent-swatch::before {
  content: "";
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--tint-sheen), var(--accent);
  box-shadow: inset 0 0 0 1px var(--line);
  forced-color-adjust: none;
  transition: box-shadow var(--duration) var(--ease), transform var(--duration) var(--ease-spring);
}

.accent-swatch:hover::before {
  transform: scale(1.08);
}

.accent-swatch:has(:checked)::before {
  box-shadow: inset 0 0 0 1px var(--line), 0 0 0 2px var(--surface), 0 0 0 4px var(--accent);
  transform: none;
}

.accent-swatch:has(:focus-visible) {
  outline: 2px solid var(--focus);
  outline-offset: 2px;
}

.accent-input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  margin: 0;
  border: 0;
  border-radius: 50%;
  opacity: 0;
  cursor: inherit;
}

@media (pointer: coarse) {
  .accent-swatches {
    gap: 0;
    margin-inline-start: -10px;
  }

  .accent-swatch {
    width: var(--touch-target);
    height: var(--touch-target);
  }
}

@media (forced-colors: active) {
  .accent-swatch:has(:checked) {
    outline: 2px solid Highlight;
    outline-offset: 2px;
  }
}

.backup-picker {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
  margin-top: 12px;
}

.backup-picker input {
  width: 100%;
  min-width: 0;
}

.backup-picker input::file-selector-button {
  min-height: 38px;
  margin-inline-end: 8px;
  padding: 8px 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-control);
  background: var(--surface);
  color: var(--accent-ink);
  font: inherit;
  font-size: var(--text-small);
  font-weight: 600;
  cursor: pointer;
}

.backup-picker input:enabled::file-selector-button:hover {
  background: var(--surface-hover);
}

.backup-picker input:disabled::file-selector-button {
  background: var(--disabled-surface);
  color: var(--disabled-ink);
  cursor: default;
}

.backup-control, .reset-control {
  margin-top: 12px;
}

.reset-warning {
  padding: var(--space-3);
  border-left: 3px solid var(--error);
  border-radius: var(--radius-control);
  background: var(--error-surface);
  color: var(--error);
  line-height: 1.6;
}

@media (width < 768px) {
  .backup-picker input::file-selector-button {
    min-height: var(--touch-target);
  }
}
</style>

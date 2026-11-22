<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  previewBackup, readSettings, restoreBackup, restoreEventKey, saveSettings, summaryModules,
} from '../settings'
import type { SummaryModule } from '../settings'
import '../planning.css'

const summaries = ref<SummaryModule[]>()
const loading = ref(true)
const saving = ref(false)
const settingsError = ref('')
const settingsNotice = ref('')

const picker = ref<HTMLInputElement>()
const selectedFile = ref<File>()
const preview = ref<Awaited<ReturnType<typeof previewBackup>>>()
const operation = ref<'export' | 'preview' | 'restore'>()
const backupError = ref('')
const backupNotice = ref('')
const exportTime = computed(() => preview.value && new Date(preview.value.exportedAt).toLocaleString('zh-CN'))

async function loadSettings() {
  loading.value = true
  settingsError.value = ''
  try {
    summaries.value = (await readSettings()).homeSummaries
  } catch (error) {
    settingsError.value = (error as Error).message
  } finally {
    loading.value = false
  }
}

async function submitSettings() {
  if (!summaries.value || saving.value || operation.value === 'restore') return
  saving.value = true
  settingsError.value = ''
  settingsNotice.value = ''
  try {
    summaries.value = (await saveSettings(summaries.value)).homeSummaries
    settingsNotice.value = '已保存首页摘要设置。'
  } catch (error) {
    settingsError.value = (error as Error).message
  } finally {
    saving.value = false
  }
}

async function downloadBackup() {
  operation.value = 'export'
  backupError.value = ''
  backupNotice.value = ''
  try {
    const response = await fetch('/api/backup')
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
  if (!file) return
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
    settingsNotice.value = ''
    await loadSettings()
    backupNotice.value = '备份已恢复。'
    try {
      localStorage.setItem(restoreEventKey, String(Date.now()))
    } catch {
      // This tab has already reloaded its settings.
    }
  } catch (error) {
    backupError.value = (error as Error).message
  } finally {
    operation.value = undefined
  }
}

onMounted(loadSettings)
</script>

<template>
  <header class="page-header"><h1>数据与设置</h1></header>
  <div class="planning-view">
    <section class="panel planning-panel" aria-label="首页摘要设置">
      <h2>首页摘要设置</h2>
      <p v-if="loading" role="status" class="loading">正在读取设置…</p>
      <form v-else-if="summaries" class="planning-form" @submit.prevent="submitSettings">
        <label v-for="module in summaryModules" :key="module.name" class="planning-check">
          <input v-model="summaries" type="checkbox" :value="module.name" :disabled="saving || operation === 'restore'" />
          {{ module.label }}
        </label>
        <div class="planning-actions planning-wide">
          <button class="primary-button" type="submit" :disabled="saving || operation === 'restore'">保存首页摘要设置</button>
          <p v-if="settingsNotice" class="planning-meta" role="status">{{ settingsNotice }}</p>
        </div>
      </form>
      <p v-if="settingsError" class="error-message" role="alert">{{ settingsError }}</p>
      <button v-if="settingsError && !summaries" class="secondary-button" type="button" @click="loadSettings">重新加载</button>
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
        <p v-if="operation" class="planning-meta backup-control" role="status">正在{{ operation === 'restore' ? '恢复' : operation === 'preview' ? '验证' : '导出' }}备份…</p>
        <p v-if="backupError" class="error-message backup-control" role="alert">{{ backupError }}</p>
        <p v-if="backupNotice" class="planning-meta backup-control" role="status">{{ backupNotice }}</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.backup-picker {
  display: grid;
  gap: 8px;
  margin-top: 10px;
}

.backup-control {
  margin-top: 10px;
}
</style>

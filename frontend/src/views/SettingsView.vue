<script setup lang="ts">
import { computed, onMounted, ref, useId, useTemplateRef } from 'vue'
import AppUpdate from '@/components/AppUpdate.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button } from '@/components/ui/button'
import { confirm } from '@/components/ui/confirm'
import { FormDialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { FileInput } from '@/components/ui/file-input'
import { Icon } from '@/components/ui/icon'
import { Input } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { Switch } from '@/components/ui/switch'
import { toast } from '@/components/ui/toast'
import { localePreference, setLocale, t } from '@/i18n'
import type { LocalePreference } from '@/i18n'
import { formatDateTime } from '@/i18n/format'
import { pageIcon } from '@/navigation'
import { notifyDataReplaced, previewBackup, readSettings, resetAllData, restoreBackup, saveSettings, summaryModules } from '@/settings'
import type { SummaryModule } from '@/settings'
import { accent, accents, setAccent, setThemePreference, themePreference, themes } from '@/theme'
import { androidApp, cloudMode, lifeosFetch } from '@/transport'

// ---------- Appearance ----------
const accentLabel = useId()
const themeOptions = computed(() => themes.map((value) => ({ value, label: t(`settings.theme.${value}`) })))
// A language is named in itself, so it can be found from any other one.
const languageOptions = computed<{ value: LocalePreference; label: string }[]>(() => [
  { value: 'system', label: t('settings.theme.system') }, { value: 'zh-CN', label: '中文' }, { value: 'en', label: 'English' },
])

// ---------- Boards on the home page ----------
const summaries = ref<SummaryModule[]>()
const loadError = ref('')
let savedSummaries: SummaryModule[] = []
let queue: Promise<unknown> = Promise.resolve()

async function loadSettings() {
  loadError.value = ''
  try {
    summaries.value = savedSummaries = (await readSettings()).homeSummaries
  } catch (cause) {
    loadError.value = (cause as Error).message
  }
}

// The switch moves at once. Saves follow one another, so the last one sent is also the last one kept.
function toggleSummary(module: SummaryModule, on: boolean) {
  const next = summaryModules.filter((name) => name === module ? on : summaries.value?.includes(name))
  summaries.value = next
  queue = queue.then(() => saveSettings(next)).then(
    ({ homeSummaries }) => { savedSummaries = homeSummaries },
    (cause: Error) => {
      summaries.value = savedSummaries
      toast(cause.message, { error: true })
    },
  )
}

// ---------- Backup ----------
const operation = ref<'export' | 'preview' | 'reset'>()
const picker = useTemplateRef('picker')
const chosenFile = ref<File>()

async function exportBackup() {
  operation.value = 'export'
  try {
    if (cloudMode && androidApp) {
      if (!(await lifeosFetch('/api/health')).ok) throw new Error(t('settings.deviceRefused'))
      const link = document.createElement('a')
      link.href = '/api/backup?native=1'
      link.click()
      return
    }
    const response = await lifeosFetch('/api/backup')
    if (!response.ok) throw new Error(t('settings.exportFailed'))
    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement('a')
    link.href = url
    link.download = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1] ?? 'LifeOS.lifeos'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 30_000)
    toast(t('settings.exported'))
  } catch (cause) {
    toast((cause as Error).message, { error: true })
  } finally {
    operation.value = undefined
  }
}

// Choosing a file checks it and then asks, with what it holds, before anything is replaced.
async function chooseBackup(file?: File) {
  chosenFile.value = file
  if (!file) return
  operation.value = 'preview'
  try {
    const { confirmation, exportedAt } = await previewBackup(file)
    const restored = await confirm({
      title: t('settings.restoreTitle'), description: t('settings.restoreNote'),
      details: [t('settings.restoreFile', { name: file.name }), t('settings.restoreTime', { time: formatDateTime(exportedAt) })],
      confirmLabel: t('settings.restoreConfirm'), destructive: true, action: () => restoreBackup(file, confirmation),
    })
    if (restored) {
      notifyDataReplaced()
      await loadSettings()
      toast(t('settings.restored'))
    }
  } catch (cause) {
    toast((cause as Error).message, { error: true })
  } finally {
    operation.value = undefined
    picker.value?.reset()
  }
}

// ---------- Reset ----------
const resetting = ref(false)
const resetText = ref('')
const resetError = ref('')

function openReset() {
  resetText.value = ''
  resetError.value = ''
  resetting.value = true
}

async function reset() {
  operation.value = 'reset'
  resetError.value = ''
  try {
    summaries.value = savedSummaries = (await resetAllData()).homeSummaries
    notifyDataReplaced()
    resetting.value = false
    toast(t('settings.resetDone'))
  } catch (cause) {
    resetError.value = (cause as Error).message
  } finally {
    operation.value = undefined
  }
}

// ---------- Installed apps ----------
// The web pages are always the deployed version; only the Android and Windows apps have updates to install.
const androidUpdate = androidApp && !__LIFEOS_PUBLIC__
const windowsVersion = ref<string>()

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
  <PageHeader :title="t('nav.settings')" />
  <AppUpdate v-if="androidUpdate || windowsVersion" :busy="Boolean(operation)" :windows-version="windowsVersion" />

  <Panel :title="t('settings.appearance')">
    <p class="text-muted-foreground">{{ t('settings.appearanceNote') }}</p>
    <div class="flex flex-wrap gap-x-6 gap-y-3">
      <Field :label="t('settings.themeLabel')" group>
        <div><SegmentedControl :label="t('settings.themeLabel')" :options="themeOptions" :model-value="themePreference" @update:model-value="setThemePreference" /></div>
      </Field>
      <Field :label="t('settings.language')" group>
        <div><SegmentedControl :label="t('settings.language')" :options="languageOptions" :model-value="localePreference" @update:model-value="setLocale" /></div>
      </Field>
    </div>
    <div class="grid gap-1">
      <p :id="accentLabel" class="text-caption font-medium text-muted-foreground">{{ t('settings.accentLabel') }} <span class="text-foreground" aria-hidden="true">{{ t(`settings.accent.${accent}`) }}</span></p>
      <!-- Every swatch carries its preset's data-accent, so --primary is that preset's fill in the current appearance. -->
      <div class="-ml-1 flex flex-wrap" role="radiogroup" :aria-labelledby="accentLabel">
        <label
          v-for="option in accents" :key="option" :data-accent="option"
          class="relative grid size-6 cursor-pointer place-items-center rounded-full has-focus-visible:outline-2 has-focus-visible:outline-ring pointer-coarse:size-8"
        >
          <input class="peer absolute inset-0 cursor-pointer opacity-0" type="radio" name="accent" :value="option" :aria-label="t(`settings.accent.${option}`)" :checked="accent === option" @change="setAccent(option)" />
          <span class="grid size-4 place-items-center rounded-full bg-primary text-primary-foreground outline-offset-2 outline-primary transition-[scale] peer-checked:outline-2 hover:scale-108 forced-color-adjust-none">
            <Icon v-if="accent === option" name="check" :size="16" />
          </span>
        </label>
      </div>
    </div>
  </Panel>

  <Panel :title="t('settings.summaries')">
    <p class="text-muted-foreground">{{ t('settings.summariesNote') }}</p>
    <AsyncContent :ready="Boolean(summaries)" :error="loadError" @retry="loadSettings">
      <ul class="grid gap-x-6 md:grid-cols-2">
        <li v-for="name in summaryModules" :key="name" class="flex min-h-(--touch-target) items-center gap-2">
          <Icon :name="pageIcon[name]" class="text-muted-foreground" /><span class="flex-1 font-medium">{{ t(`nav.${name}`) }}</span>
          <Switch :model-value="summaries!.includes(name)" :label="t('settings.showSummary', { page: t(`nav.${name}`) })" :disabled="operation === 'reset'" @update:model-value="toggleSummary(name, $event)" />
        </li>
      </ul>
    </AsyncContent>
  </Panel>

  <Panel :title="t('settings.backup')">
    <div class="grid gap-x-6 gap-y-4 md:grid-cols-2">
      <section class="grid content-start gap-2">
        <h3 class="font-semibold">{{ t('settings.export') }}</h3>
        <p class="text-muted-foreground">{{ t('settings.exportNote') }}</p>
        <div><Button icon="download" :loading="operation === 'export'" :disabled="Boolean(operation)" @click="exportBackup">{{ t('settings.exportButton') }}</Button></div>
      </section>
      <section class="grid content-start gap-2">
        <h3 class="font-semibold">{{ t('settings.import') }}</h3>
        <p class="text-muted-foreground">{{ t('settings.importNote') }}</p>
        <FileInput ref="picker" :model-value="chosenFile" accept=".lifeos" :label="t('settings.importButton')" :disabled="Boolean(operation)" @update:model-value="chooseBackup" />
        <p v-if="operation === 'preview'" class="sr-only" role="status">{{ t('settings.checking') }}</p>
      </section>
    </div>
  </Panel>

  <slot name="device-authorization" />

  <Panel :title="t('settings.reset')">
    <p class="text-muted-foreground">{{ t('settings.resetNote') }}</p>
    <div><Button variant="destructive" :disabled="Boolean(operation)" @click="openReset">{{ t('settings.resetButton') }}</Button></div>
    <FormDialog
      destructive :open="resetting" :title="t('settings.reset')" :submit-label="t('settings.resetConfirm')" :submit-disabled="resetText.trim() !== t('settings.resetPhrase')"
      :busy="operation === 'reset'" :error="resetError" @submit="reset" @close="resetting = false"
    >
      <p class="rounded-control bg-destructive-soft p-2 text-destructive" role="alert">{{ t('settings.resetWarning') }}</p>
      <Field :label="t('settings.resetLabel')" :hint="t('settings.resetInstruction', { phrase: t('settings.resetPhrase') })"><Input v-model="resetText" maxlength="64" autocomplete="off" autofocus /></Field>
    </FormDialog>
  </Panel>
</template>

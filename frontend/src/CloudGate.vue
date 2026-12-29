<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import App from './App.vue'
import BrandLink from './components/shell/BrandLink.vue'
import { Button, IconButton } from './components/ui/button'
import { Field } from './components/ui/field'
import { Input } from './components/ui/input'
import { Panel } from './components/ui/panel'
import { t } from './i18n'
import type { MessageKey } from './i18n'
import { forgetJournalDrafts } from './journal-drafts'

const state = ref<'checking' | 'signed-out' | 'signed-in' | 'unavailable'>('checking')
const email = ref('')
const password = ref('')
const deviceAccess = ref(false)
const deviceKey = ref('')
const error = ref<MessageKey>()
const pending = ref(false)
const authExpiredEvent = 'lifeos:auth-expired'

function expireSession() {
  if (state.value !== 'signed-in') return
  state.value = 'signed-out'
  error.value = deviceAccess.value ? 'auth.deviceExpired' : 'auth.expired'
}

async function checkSession() {
  if (pending.value) return
  const previousState = state.value
  pending.value = true
  try {
    const response = await fetch('/api/auth/session', { cache: 'no-store' })
    if (state.value !== previousState) return
    if (response.ok || response.status === 401) {
      const session = await response.json() as { deviceAccess?: boolean }
      if (state.value !== previousState) return
      deviceAccess.value = session.deviceAccess === true
    }
    if (response.ok) state.value = 'signed-in'
    else if (response.status === 401) {
      if (previousState === 'signed-in') expireSession()
      else state.value = 'signed-out'
    } else throw new Error()
  } catch {
    if (state.value !== 'signed-in') state.value = 'unavailable'
  } finally {
    pending.value = false
  }
}

async function authorize() {
  if (pending.value) return
  pending.value = true
  error.value = undefined
  try {
    const route = deviceAccess.value ? 'device' : 'login'
    const credentials = deviceAccess.value
      ? { key: deviceKey.value.trim() }
      : { email: email.value, password: password.value }
    const response = await fetch(`/api/auth/${route}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(credentials),
    })
    if (response.ok) {
      state.value = 'signed-in'
    } else if (response.status === 401) {
      error.value = deviceAccess.value ? 'auth.deviceFailed' : 'auth.logInFailed'
    } else if (response.status === 429) {
      error.value = 'auth.tooManyAttempts'
    } else {
      throw new Error()
    }
  } catch {
    error.value = deviceAccess.value ? 'auth.deviceUnavailable' : 'auth.logInUnavailable'
  } finally {
    password.value = ''
    deviceKey.value = ''
    pending.value = false
  }
}

async function logout() {
  if (pending.value) return
  pending.value = true
  error.value = undefined
  try {
    const response = await fetch('/api/auth/logout', { method: 'POST' })
    if (!response.ok) throw new Error()
    forgetJournalDrafts()
    state.value = 'signed-out'
    error.value = undefined
  } catch {
    error.value = deviceAccess.value ? 'auth.deviceCancelFailed' : 'auth.logOutFailed'
  } finally {
    pending.value = false
  }
}

function refreshSession() {
  if (state.value === 'signed-in' && document.visibilityState === 'visible') void checkSession()
}

onMounted(() => {
  void checkSession()
  document.addEventListener('visibilitychange', refreshSession)
  window.addEventListener(authExpiredEvent, expireSession)
})
onUnmounted(() => {
  document.removeEventListener('visibilitychange', refreshSession)
  window.removeEventListener(authExpiredEvent, expireSession)
})
</script>

<template>
  <App v-if="state === 'signed-in'">
    <template v-if="!deviceAccess" #account="{ compact }">
      <IconButton v-if="compact" icon="logOut" :label="t('shell.logOut')" :loading="pending" @click="logout" />
      <Button v-else variant="ghost" size="sm" icon="logOut" class="w-full justify-start pl-2 max-md:justify-center" :loading="pending" @click="logout">{{ t('shell.logOut') }}</Button>
      <p v-if="error" class="mt-1 text-caption text-destructive" role="alert">{{ t(error) }}</p>
    </template>
    <template v-if="deviceAccess" #device-authorization>
      <Panel :title="t('auth.device')">
        <p class="text-muted-foreground">{{ t('auth.deviceCancelHint') }}</p>
        <div><Button :loading="pending" @click="logout">{{ t('auth.deviceCancel') }}</Button></div>
        <p v-if="error" class="text-destructive" role="alert">{{ t(error) }}</p>
      </Panel>
    </template>
  </App>
  <main v-else class="grid min-h-dvh place-items-center p-(--page-gutter)">
    <Panel class="w-full max-w-sm">
      <h1><BrandLink /></h1>
      <p v-if="state === 'checking'" class="text-muted-foreground" role="status">{{ t('auth.connecting') }}</p>
      <template v-else-if="state === 'unavailable'">
        <p class="text-destructive" role="alert">{{ t('auth.unreachable') }}</p>
        <Button :loading="pending" @click="checkSession">{{ t('common.retry') }}</Button>
      </template>
      <form v-else class="grid gap-3" @submit.prevent="authorize">
        <template v-if="deviceAccess">
          <p class="text-muted-foreground">{{ t('auth.deviceHint') }}</p>
          <Field :label="t('auth.deviceKey')"><Input v-model="deviceKey" type="password" name="device-key" maxlength="43" required /></Field>
        </template>
        <template v-else>
          <Field :label="t('auth.email')"><Input v-model="email" type="email" name="email" autocomplete="username" maxlength="254" required /></Field>
          <Field :label="t('auth.password')"><Input v-model="password" type="password" name="password" autocomplete="current-password" maxlength="4096" required /></Field>
        </template>
        <p v-if="error" class="text-destructive" role="alert">{{ t(error) }}</p>
        <Button type="submit" variant="primary" :loading="pending">{{ t(deviceAccess ? 'auth.authorize' : 'auth.logIn') }}</Button>
      </form>
    </Panel>
  </main>
</template>

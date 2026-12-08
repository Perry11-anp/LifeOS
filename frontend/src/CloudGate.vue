<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import App from './App.vue'

const state = ref<'checking' | 'signed-out' | 'signed-in' | 'unavailable'>('checking')
const email = ref('')
const password = ref('')
const deviceAccess = ref(false)
const deviceKey = ref('')
const error = ref('')
const pending = ref(false)
const authExpiredEvent = 'lifeos:auth-expired'

function expireSession() {
  if (state.value !== 'signed-in') return
  state.value = 'signed-out'
  error.value = deviceAccess.value ? '此设备的授权已失效，请重新授权。' : '登录状态已失效，请重新登录。'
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
  error.value = ''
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
      error.value = deviceAccess.value ? '设备授权码无效，请检查后重试。' : '登录失败，请检查邮箱和密码。'
    } else if (response.status === 429) {
      error.value = '登录尝试过多，请稍后重试。'
    } else {
      throw new Error()
    }
  } catch {
    error.value = deviceAccess.value ? '设备授权暂时不可用，请稍后重试。' : '登录暂时不可用，请稍后重试。'
  } finally {
    password.value = ''
    deviceKey.value = ''
    pending.value = false
  }
}

async function logout() {
  if (pending.value) return
  pending.value = true
  error.value = ''
  try {
    const response = await fetch('/api/auth/logout', { method: 'POST' })
    if (!response.ok) throw new Error()
    state.value = 'signed-out'
    error.value = ''
  } catch {
    error.value = deviceAccess.value ? '取消设备授权失败，请重试。' : '退出登录失败，请重试。'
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
    <template v-if="!deviceAccess" #account>
      <div class="cloud-account">
        <button class="secondary-button" type="button" :disabled="pending" @click="logout">
          退出登录
        </button>
        <p v-if="error" class="cloud-error" role="alert">{{ error }}</p>
      </div>
    </template>
    <template v-if="deviceAccess" #device-authorization>
      <section class="panel planning-panel" aria-labelledby="device-authorization-heading">
        <h2 id="device-authorization-heading">设备授权</h2>
        <p class="planning-meta">取消后，此设备需要重新输入授权码才能进入 LifeOS。</p>
        <button class="secondary-button" type="button" :disabled="pending" @click="logout">
          取消此设备授权
        </button>
        <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      </section>
    </template>
  </App>
  <main v-else class="cloud-login">
    <section class="panel cloud-login-panel" aria-labelledby="cloud-login-title">
      <h1 id="cloud-login-title" class="brand"><span class="brand-mark" aria-hidden="true"></span> LifeOS</h1>
      <p v-if="state === 'checking'" role="status">正在连接…</p>
      <template v-else-if="state === 'unavailable'">
        <p class="cloud-error" role="alert">无法连接 LifeOS，请检查网络后重试。</p>
        <button class="secondary-button" type="button" :disabled="pending" @click="checkSession">重试</button>
      </template>
      <form v-else class="planning-form cloud-login-form" @submit.prevent="authorize">
        <template v-if="deviceAccess">
          <p class="planning-meta">此设备只需授权一次，下次打开可直接进入。</p>
          <label>设备授权码 <input v-model="deviceKey" type="password" name="device-key" autocomplete="off" maxlength="43" required /></label>
        </template>
        <template v-else>
          <label>邮箱 <input v-model="email" type="email" name="email" autocomplete="username" maxlength="254" required /></label>
          <label>密码 <input v-model="password" type="password" name="password" autocomplete="current-password" maxlength="4096" required /></label>
        </template>
        <p v-if="error" class="cloud-error" role="alert">{{ error }}</p>
        <button class="primary-button" type="submit" :disabled="pending">
          {{ deviceAccess ? (pending ? '正在授权…' : '授权此设备') : (pending ? '正在登录…' : '登录') }}
        </button>
      </form>
    </section>
  </main>
</template>

<style scoped>
.cloud-login {
  display: grid;
  place-items: center;
  min-height: 100vh;
  min-height: 100dvh;
  padding: var(--space-4);
}

.cloud-login-panel {
  width: min(100%, 26rem);
  padding: var(--panel-padding);
}

.cloud-login-panel h1 {
  margin: 0;
}

.cloud-login-form {
  grid-template-columns: minmax(0, 1fr);
}

.cloud-login-form :is(input, button), .cloud-account button {
  min-height: 44px;
}

.cloud-account {
  margin-top: var(--space-4);
}

.cloud-account button {
  width: 100%;
}

.cloud-error {
  color: var(--error);
  margin: 0;
}

.cloud-login-panel > .cloud-error {
  margin-block: var(--space-3);
}
</style>

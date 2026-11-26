<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import App from './App.vue'

const state = ref<'checking' | 'signed-out' | 'signed-in' | 'unavailable'>('checking')
const email = ref('')
const password = ref('')
const error = ref('')
const pending = ref(false)
const authExpiredEvent = 'lifeos:auth-expired'

function expireSession() {
  if (state.value !== 'signed-in') return
  state.value = 'signed-out'
  error.value = '登录状态已失效，请重新登录。'
}

async function checkSession() {
  if (pending.value) return
  const previousState = state.value
  pending.value = true
  try {
    const response = await fetch('/api/auth/session', { cache: 'no-store' })
    if (state.value !== previousState) return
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

async function login() {
  if (pending.value) return
  pending.value = true
  error.value = ''
  try {
    const response = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: email.value, password: password.value }),
    })
    if (response.ok) {
      state.value = 'signed-in'
    } else if (response.status === 401) {
      error.value = '登录失败，请检查邮箱和密码。'
    } else if (response.status === 429) {
      error.value = '登录尝试过多，请稍后重试。'
    } else {
      throw new Error()
    }
  } catch {
    error.value = '登录暂时不可用，请稍后重试。'
  } finally {
    password.value = ''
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
    error.value = '退出登录失败，请重试。'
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
    <template #account>
      <div class="cloud-account">
        <button class="secondary-button" type="button" :disabled="pending" @click="logout">退出登录</button>
        <p v-if="error" class="cloud-error" role="alert">{{ error }}</p>
      </div>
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
      <form v-else class="planning-form cloud-login-form" @submit.prevent="login">
        <label>邮箱 <input v-model="email" type="email" name="email" autocomplete="username" maxlength="254" required /></label>
        <label>密码 <input v-model="password" type="password" name="password" autocomplete="current-password" maxlength="4096" required /></label>
        <p v-if="error" class="cloud-error" role="alert">{{ error }}</p>
        <button class="primary-button" type="submit" :disabled="pending">{{ pending ? '正在登录…' : '登录' }}</button>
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

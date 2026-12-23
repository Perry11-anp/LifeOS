import { createApp } from 'vue'
import App from './App.vue'
import { initLocale } from './i18n'
import { router } from './router'
import { initTheme } from './theme'
import './styles/index.css'

initTheme()

async function start() {
  const root = import.meta.env.VITE_LIFEOS_CLOUD === '1' && !__LIFEOS_PUBLIC__
    ? (await import('./CloudGate.vue')).default
    : App
  await initLocale()
  createApp(root).use(router).mount('#app')
}
void start()

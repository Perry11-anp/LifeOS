import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import './styles.css'
import './planning.css'

if (import.meta.env.VITE_LIFEOS_CLOUD === '1' && !__LIFEOS_PUBLIC__) {
  void import('./CloudGate.vue').then(({ default: CloudGate }) => createApp(CloudGate).use(router).mount('#app'))
} else {
  createApp(App).use(router).mount('#app')
}

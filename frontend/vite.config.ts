import { randomUUID } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const backendOrigin = 'http://127.0.0.1:8765'
const appVersion = (JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8')) as {
  version: string
}).version

export default defineConfig({
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  plugins: [
    vue(),
    tailwindcss(),
    {
      // version.json tells which build a deployment serves.
      name: 'lifeos-build-version',
      apply: 'build',
      generateBundle() {
        const build = { id: randomUUID(), version: appVersion, builtAt: new Date().toISOString() }
        this.emitFile({ type: 'asset', fileName: 'version.json', source: JSON.stringify(build) })
      },
    },
  ],
  define: {
    __LIFEOS_PUBLIC__: Boolean(process.env.LIFEOS_PUBLIC_OWNER_ID),
  },
  server: {
    proxy: {
      '/api': {
        target: backendOrigin,
        changeOrigin: true,
        configure(proxy) {
          proxy.on('proxyReq', (request, incoming) => {
            if (incoming.headers.origin === `http://${incoming.headers.host}`) {
              request.setHeader('origin', backendOrigin)
            }
          })
        },
      },
    },
  },
})

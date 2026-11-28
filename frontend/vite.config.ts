import { randomUUID } from 'node:crypto'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const backendOrigin = 'http://127.0.0.1:8765'

export default defineConfig(({ command }) => {
  const build = command === 'build'
    ? { id: randomUUID(), builtAt: new Date().toISOString() }
    : { id: 'development', builtAt: '' }
  const version = JSON.stringify(build)

  return {
    plugins: [
      vue(),
      {
        name: 'lifeos-build-version',
        apply: 'build',
        generateBundle() {
          this.emitFile({ type: 'asset', fileName: 'version.json', source: version })
        },
      },
    ],
    define: { __LIFEOS_BUILD__: version },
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
  }
})

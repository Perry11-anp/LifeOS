import { randomUUID } from 'node:crypto'
import { readFileSync } from 'node:fs'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const backendOrigin = 'http://127.0.0.1:8765'
const appVersion = (JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8')) as {
  version: string
}).version

export default defineConfig(({ command }) => {
  const build = command === 'build'
    ? { id: randomUUID(), version: appVersion, builtAt: new Date().toISOString() }
    : { id: 'development', version: appVersion, builtAt: '' }
  const version = JSON.stringify(build)

  return {
    plugins: [
      vue(),
      {
        // Every reicon module carries an outline and a filled drawing; the app only draws outlines (AppIcon.vue),
        // so the filled one is dropped before bundling instead of shipping twice the icon data on first load.
        name: 'lifeos-outline-icons',
        transform(code, id) {
          if (!/[\\/]reicon[\\/]icons[\\/][^\\/]+\.js$/.test(id)) return null
          return code.replace(/,\s*F: `[^`]*`|F: `[^`]*`,\s*/, '')
        },
      },
      {
        name: 'lifeos-build-version',
        apply: 'build',
        generateBundle() {
          this.emitFile({ type: 'asset', fileName: 'version.json', source: version })
        },
      },
    ],
    define: {
      __LIFEOS_BUILD__: version,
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
  }
})

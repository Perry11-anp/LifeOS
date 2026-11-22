import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const backendOrigin = 'http://127.0.0.1:8765'

export default defineConfig({
  plugins: [vue()],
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

import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'

// Flask backend for the dev proxy. Override with FLASK_URL if it runs on another port.
const flaskUrl = process.env.FLASK_URL || 'http://localhost:5000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    vue(),
    vueDevTools(),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      '@xxx': fileURLToPath(new URL('../../../../L1_Html_Client/assets', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: flaskUrl,
        changeOrigin: true
      },
      // Shared theme and photos live in the Flask static folder.
      '/assets': {
        target: flaskUrl,
        changeOrigin: true
      }
    }
  },
})

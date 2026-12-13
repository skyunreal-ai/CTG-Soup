import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { resolve } from 'path'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
    },
  },
  server: {
    host: '0.0.0.0',
    allowedHosts: true,
    port: 10000,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:10001',
        changeOrigin: true,
      },
      '/storage': {
        target: 'http://127.0.0.1:10001',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://127.0.0.1:10001',
        ws: true,
      },
    },
  },
})

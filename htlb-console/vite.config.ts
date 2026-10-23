import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// dev 走根路径（5177）；构建产物由后端 8088 托管在 /console/ 下（单端口访问）。
// mode=divination 时输出到 dist-divination（8080 只展示排盘三件套），两份产物互不覆盖。
export default defineConfig(({ command, mode }) => ({
  base: command === 'build' ? '/console/' : '/',
  build: {
    outDir: mode === 'divination' ? 'dist-divination' : 'dist',
    emptyOutDir: true,
  },
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5177,
    strictPort: true,
    host: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8088',
        changeOrigin: true,
      },
    },
  },
}))

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 前端开发服务器固定 5176,/api 代理到后端 8088
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5176,
    strictPort: true,
    host: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8088',
        changeOrigin: true,
      },
    },
  },
})

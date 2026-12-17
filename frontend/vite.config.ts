import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 开发环境把 /api 与 /files 转发给本地的 FastAPI 后端，避免浏览器跨域问题。
// 启动后端：uvicorn backend.main:app --host 127.0.0.1 --port 8000
const backend = 'http://127.0.0.1:8000'

const proxy = {
  '/api': { target: backend, changeOrigin: true },
  '/files': { target: backend, changeOrigin: true },
}

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy,
  },
  preview: {
    port: 4173,
    proxy,
  },
})

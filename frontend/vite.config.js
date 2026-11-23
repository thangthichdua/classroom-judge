import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Giữ nguyên đường dẫn API (không thêm tiền tố /api): cookie refresh của backend gắn path=/auth
const API = process.env.API_URL || 'http://localhost:8000'
const paths = ['/auth', '/classrooms', '/assignments', '/submissions', '/test-cases', '/similarity-alerts', '/algebra', '/bank', '/files']

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      ...Object.fromEntries(paths.map((p) => [p, API])),
      '/ws': { target: API, ws: true }, // cả /ws-ticket (HTTP) và /ws (WebSocket)
    },
  },
  test: { environment: 'node' },
})

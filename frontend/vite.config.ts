import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const apiTarget = process.env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    proxy: {
      '/auth': apiTarget,
      '/clients': apiTarget,
      '/client': apiTarget,
      '/admin': apiTarget,
      '/trainer': apiTarget,
      '/membership-types': apiTarget,
      '/memberships': apiTarget,
      '/payments': apiTarget,
      '/visits': apiTarget,
      '/tasks': apiTarget,
      '/body-metrics': apiTarget,
    },
  },
})

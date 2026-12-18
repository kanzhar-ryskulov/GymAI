import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    proxy: {
      '/auth': 'http://127.0.0.1:8000',
      '/clients': 'http://127.0.0.1:8000',
      '/client': 'http://127.0.0.1:8000',
      '/admin': 'http://127.0.0.1:8000',
      '/membership-types': 'http://127.0.0.1:8000',
      '/memberships': 'http://127.0.0.1:8000',
      '/payments': 'http://127.0.0.1:8000',
      '/visits': 'http://127.0.0.1:8000',
      '/tasks': 'http://127.0.0.1:8000',
      '/body-metrics': 'http://127.0.0.1:8000',
    },
  },
})

import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/questions': 'http://localhost:8080',
      '/answers': 'http://localhost:8080',
    },
  },
})

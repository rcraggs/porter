import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/samples': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
      },
      '/songs': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
      },
      '/metadata': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
      },
      '/tag-categories': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
      },
    },
  },
})
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      strategies: 'injectManifest',
      srcDir: 'src',
      filename: 'sw.js',
      registerType: 'prompt',
      injectRegister: null,
      includeAssets: ['favicon.svg', 'favicon.ico'],
      manifest: {
        name: 'Song Ideas',
        short_name: 'Song Ideas',
        description: 'Personal song and music sample library',
        start_url: '/',
        scope: '/',
        display: 'standalone',
        background_color: '#f3f3f1',
        theme_color: '#f3f3f1',
        icons: [
          { src: '/pwa-192x192.png', sizes: '192x192', type: 'image/png' },
          { src: '/pwa-512x512.png', sizes: '512x512', type: 'image/png' },
          { src: '/pwa-maskable-512x512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      injectManifest: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg}'],
      },
      devOptions: { enabled: false },
    }),
  ],
  server: {
    proxy: {
      '/health': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/samples': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/songs': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/tag-admin': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/tag-categories': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/ingest': { target: 'http://127.0.0.1:8001', changeOrigin: true },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.js',
  },
})

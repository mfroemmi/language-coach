import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    // Reachable from other devices in the home network, for example a phone.
    host: true,
    port: 5173,
    strictPort: true,
    // The backend itself stays local; only this server talks to it.
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        configure: proxy => proxy.on('error', (_error, _request, response) => {
          if (!('writeHead' in response) || response.headersSent) return
          response.writeHead(502, { 'Content-Type': 'application/json' })
          response.end(JSON.stringify({ detail: 'The backend is not reachable. Please check that it is running.' }))
        }),
      },
    },
  },
})

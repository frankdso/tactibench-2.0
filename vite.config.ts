import type { ServerResponse } from 'node:http'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // saving goes through python -m tactibench serve; when that isn't running, say so quietly
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        configure: (proxy) =>
          proxy.on('error', (_error, _request, response) => {
            const res = response as ServerResponse
            if (res.headersSent) return
            res.writeHead(200, { 'Content-Type': 'application/json' })
            res.end('{"offline": true}')
          }),
      },
    },
  },
  build: {
    rollupOptions: {
      input: { main: 'index.html', verify: 'verify.html' },
    },
  },
})

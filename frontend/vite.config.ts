import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // The site always calls /api on its own address. In development that is
    // forwarded to FastAPI, so a phone on a tunnel works without extra setup.
    proxy: { '/api': 'http://localhost:8000' },
  },
})

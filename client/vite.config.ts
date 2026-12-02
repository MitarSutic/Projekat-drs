import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // jedan .env za ceo projekat; klijent vidi samo promenljive sa prefiksom VITE_
  envDir: '..',
  server: {
    // mora da odgovara CLIENT_URL (CORS na Engine-u)
    port: 5173,
    strictPort: true,
  },
})

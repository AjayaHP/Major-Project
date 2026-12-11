import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Admin / NOC Monitoring Dashboard running on Port 5173
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const port = parseInt(env.VITE_PORT || env.ADMIN_PORT || '5173', 10)

  return {
    plugins: [
      react(),
      tailwindcss(),
    ],
    server: {
      port: port,
      host: '0.0.0.0',
    },
    preview: {
      port: port,
      host: '0.0.0.0',
    }
  }
})

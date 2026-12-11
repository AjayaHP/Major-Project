import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Field Technician Maintenance Portal running on Port 5174
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const port = parseInt(env.VITE_PORT || env.TECHNICIAN_PORT || '5174', 10)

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


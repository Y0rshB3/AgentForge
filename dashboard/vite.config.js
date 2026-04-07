import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  // Load .env from parent directory (project root)
  const env = loadEnv(mode, process.cwd() + '/..', '')

  const apiPort = env.API_PORT || '9000'
  const dashboardPort = env.DASHBOARD_PORT || '3001'
  const appDomain = env.APP_DOMAIN || 'localhost'

  return {
    plugins: [react()],
    server: {
      port: parseInt(dashboardPort),
      proxy: {
        '/api': {
          target: `http://${appDomain}:${apiPort}`,
          changeOrigin: true,
        },
      },
    },
  }
})

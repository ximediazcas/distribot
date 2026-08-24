import { defineConfig } from 'vitest/config'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
// Los globs de vitest requieren forward slashes; path.resolve devuelve
// backslashes en Windows y ningún test llega a matchear.
const raiz = path.resolve(__dirname, '..').replace(/\\/g, '/')

export default defineConfig({
  // Permitir que Vite sirva archivos fuera de frontend/ (tests/ en raíz del proyecto)
  server: {
    fs: {
      allow: [path.resolve(__dirname, '..')],
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    include: [raiz + '/tests/frontend/**/*.test.js'],
    setupFiles: [raiz + '/tests/frontend/setup.js'],
    environmentOptions: {
      jsdom: {
        url: 'http://localhost',
      }
    },
    coverage: {
      provider: 'v8',
      reporter: ['text', 'json', 'html']
    }
  }
})

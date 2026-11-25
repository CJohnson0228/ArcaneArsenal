/// <reference types="vitest/config" />
import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin, searchForWorkspaceRoot } from 'vite'

const shared = fileURLToPath(new URL('../Shared', import.meta.url))

// Production builds forbid connections to any other site (docs/DESIGN.md §7.5 rule 5). The
// dev server needs inline scripts and a websocket for hot reload, so this applies to builds only.
// When an online feature ships, add its origin to connect-src and nowhere else.
const CSP = [
  "default-src 'self'",
  "script-src 'self' 'wasm-unsafe-eval'",
  "worker-src 'self' blob:",
  "connect-src 'self'",
  "img-src 'self' data: blob:",
  "style-src 'self' 'unsafe-inline'",
  "font-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'none'",
].join('; ')

function contentSecurityPolicy(): Plugin {
  return {
    name: 'arcane-csp',
    apply: 'build',
    transformIndexHtml: () => [
      {
        tag: 'meta',
        attrs: { 'http-equiv': 'Content-Security-Policy', content: CSP },
        injectTo: 'head-prepend',
      },
    ],
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), contentSecurityPolicy()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      '@srd': `${shared}/packs/srd-5.2`,
      '@shared': shared,
    },
  },
  server: {
    // Shared data and migrations live outside this project root.
    fs: { allow: [searchForWorkspaceRoot(process.cwd()), shared] },
  },
  // sqlite-wasm loads its own .wasm relative to itself; pre-bundling breaks that.
  optimizeDeps: { exclude: ['@sqlite.org/sqlite-wasm'] },
  worker: { format: 'es' },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
})

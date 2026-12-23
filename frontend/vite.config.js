// Copied/adapted from abhayla/algochanakya@bf9faf7:frontend/vite.config.js (ADR-047)
// Changed: @tailwindcss/vite (ADR-049); same-origin /api and /ws proxy for dev AND preview (ADR-012: the browser only
// talks to this origin); the API root is OFO_API_TARGET (default http://127.0.0.1:8000); vitest config.
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'
import { loadOpenApiPaths, makeRewrite } from './proxy-rewrite.js'

const apiTarget = process.env.OFO_API_TARGET || 'http://127.0.0.1:8000'

const proxy = {
  // Issue #934: the API refuses a socket whose Origin is neither FRONTEND_ORIGIN nor the Host it receives, so the socket
  // entries keep the browser's Host: never set changeOrigin on them (tests_app/test_socket_origin.py).
  // W-065: the strategy live socket (a WebSocket route, so not in the OpenAPI paths the /api rewrite reads). Listed first:
  // the first matching key wins. Same origin for the browser; the path is passed through unchanged.
  '/api/strategies/live': { target: apiTarget.replace(/^http/, 'ws'), ws: true },
  // W-118: the Option Chain live socket, the same way.
  '/api/market/chain/live': { target: apiTarget.replace(/^http/, 'ws'), ws: true },
  // W-114: the read-only index socket, the same way (before '/api', whose REST read /api/market/indices it would shadow)
  '/api/market/indices/live': { target: apiTarget.replace(/^http/, 'ws'), ws: true },
  // /api/health -> <apiTarget>/health; a route the API serves under /api (per docs/api/openapi.json) keeps its prefix
  '/api': { target: apiTarget, changeOrigin: true, rewrite: makeRewrite(loadOpenApiPaths()) },
  '/ws': { target: apiTarget.replace(/^http/, 'ws'), ws: true },
}

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  // #517 (REQ-048 AC-5): only VITE_-prefixed variables reach the bundle, and only the reviewed ones are read in src
  // (tests/test_bundle_inputs.py); stated here so a changed Vite default cannot widen it.
  envPrefix: 'VITE_',
  // #517: the manifest maps each source module to its chunk, so the bundle scan pins the api_key exemption to
  // the basket modules themselves, not to a chunk-name pattern (tests/test_bundle_secret_scan.py).
  build: { manifest: true },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  // 127.0.0.1 explicitly: "localhost" may resolve to IPv6 only and refuse the IPv4 address the tests use.
  server: { host: '127.0.0.1', proxy },
  preview: { host: '127.0.0.1', proxy },
  test: {
    globals: true,
    environment: 'happy-dom',
    include: ['tests/**/*.{test,spec}.{js,ts}'],
    setupFiles: ['tests/setup.js'],
    // 2026-11-01: the gate runs vitest after ~45 min of Python suites on a loaded laptop; a 2.9 s test (12 playbook
    // bodies x every step) hit the 5 s default at 5.08 s. 15 s keeps a hung test failing while giving load headroom.
    testTimeout: 15000,
  },
})

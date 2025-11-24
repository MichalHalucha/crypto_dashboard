/**
 * Konfiguracja bundlera Vite dla Crypto Dashboard (frontend).
 *
 * - Używa pluginu @vitejs/plugin-react do obsługi JSX/TSX.
 * - Domyślne porty:
 *    - dev server: 5173 (npm run dev)
 * - Punkt wejścia aplikacji: src/main.tsx
 *
 * Jeśli w przyszłości będziesz potrzebował proxy do backendu
 * (np. żeby nie pisać http://127.0.0.1:8000 w kodzie),
 * tutaj można skonfigurować `server.proxy`.
 */

import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // przykład proxy (na przyszłość):
  // server: {
  //   proxy: {
  //     '/api': 'http://127.0.0.1:8000',
  //   },
  // },
})

import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const rootDir = dirname(fileURLToPath(import.meta.url))

// La console distributeur n'a aucun réseau à contacter : tout vient du pont
// Python. La CSP est injectée seulement dans le build, pour ne pas casser le
// serveur de développement Vite (HMR websocket).
const LOCAL_CSP = [
  "default-src 'none'",
  "script-src 'self' file:",
  "style-src 'self' 'unsafe-inline' file:",
  "img-src 'self' data: file:",
  "font-src 'self' data: file:",
  "connect-src 'none'",
  "media-src 'none'",
  "object-src 'none'",
  "frame-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
].join('; ')

export default defineConfig({
  plugins: [
    react(),
    {
      name: 'jarvis-local-csp',
      apply: 'build',
      transformIndexHtml(html) {
        return html.replace(
          '<head>',
          `<head>\n    <meta http-equiv="Content-Security-Policy" content="${LOCAL_CSP}" />`,
        )
      },
    },
  ],
  base: './',
  build: {
    outDir: resolve(rootDir, '../src/jarvis/web'),
    emptyOutDir: true,
  },
})

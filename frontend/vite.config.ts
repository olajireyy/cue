import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

let lastBackendWarningAt = 0;

const cueProxy = () => ({
  target: 'http://127.0.0.1:8000',
  changeOrigin: true,
  secure: false,
  configure(proxy: any) {
    proxy.on('error', (_error: unknown, _request: unknown, response: any) => {
      const now = Date.now();
      if (now - lastBackendWarningAt > 10_000) {
        console.warn('[Cue] Backend unavailable on 127.0.0.1:8000. Start Cue with run_app.bat.');
        lastBackendWarningAt = now;
      }
      if (response && !response.headersSent) {
        response.writeHead(503, { 'Content-Type': 'application/json' });
        response.end(JSON.stringify({ error: 'Cue backend is offline. Start Cue with run_app.bat.' }));
      }
    });
  },
});

export default defineConfig({
  plugins: [react()],
  define: {
    __CUE_WEB_VERSION__: JSON.stringify(process.env.npm_package_version || '1.0.0'),
    __CUE_WEB_BUILT_AT__: JSON.stringify(new Date().toISOString()),
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 5173,
    strictPort: true,
    host: true,
    proxy: {
      '/api': cueProxy(),
      '/confirm': cueProxy(),
      '/dismiss': cueProxy(),
      '/whatsapp': cueProxy(),
      '/email': cueProxy(),
      '/history': cueProxy(),
      '/scan': cueProxy(),
    },
  },
});

import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import localServices from '../config/local-services.json' with {type: 'json'};

export default defineConfig({
  plugins: [react()],
  server: {
    host: localServices.host, port: localServices.webPort, strictPort: true,
    proxy: { '/api': { target: `http://${localServices.host}:${process.env.MUSEUM_API_PORT || localServices.apiPort}`, changeOrigin: true } },
  },
  build: { rollupOptions: { output: { manualChunks: { math: ['katex'], code: ['highlight.js/lib/core'] } } } },
});

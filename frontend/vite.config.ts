import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1', port: 5173, strictPort: true,
    proxy: { '/api': { target: `http://127.0.0.1:${process.env.MUSEUM_API_PORT || 8000}`, changeOrigin: true } },
  },
  build: { rollupOptions: { output: { manualChunks: { math: ['katex'], code: ['highlight.js/lib/core'] } } } },
});

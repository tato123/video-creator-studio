import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// `npm run dev` serves the interface with hot reload and passes everything else to the studio server (`./studio app --no-open`).
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:4780', '/recorder': 'http://127.0.0.1:4780' } },
  build: { outDir: 'dist', emptyOutDir: true },
});

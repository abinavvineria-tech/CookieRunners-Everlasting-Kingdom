import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

/**
 * Dashboard build configuration.
 *
 * The dashboard is the single web entry point: it hosts the management UI
 * and loads every game bundle as a lazily-imported route.
 */
export default defineConfig({
  plugins: [react()],
  base: './',
  server: {
    host: '0.0.0.0',
    port: 5174,
    proxy: {
      '/api': {
        target: process.env.EVERBLOOM_API_URL ?? 'http://127.0.0.1:4319',
        changeOrigin: true,
      },
    },
  },
  preview: {
    host: '0.0.0.0',
    port: 4174,
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    chunkSizeWarningLimit: 1400,
    rollupOptions: {
      output: {
        manualChunks: {
          react: ['react', 'react-dom'],
        },
      },
    },
  },
});

import { defineConfig } from 'vite';
import { resolve } from 'node:path';

export default defineConfig({
  build: {
    rollupOptions: { input: { studio: resolve('index.html'), player: resolve('player.html') } },
    target: 'es2019',
  },
});

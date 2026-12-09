import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';
import { fileURLToPath } from 'node:url';

const syntheticDataDirectory = fileURLToPath(new URL('../data/synthetic', import.meta.url));

export default defineConfig({
  plugins: [react()],
  server: {
    fs: { allow: [process.cwd(), syntheticDataDirectory] },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    restoreMocks: true,
    unstubGlobals: true,
  },
});

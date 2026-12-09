import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv, type Plugin } from 'vite';
import { fileURLToPath } from 'node:url';

const canonicalLocalHostPlugin: Plugin = {
  name: 'chieta-canonical-local-host',
  configureServer(server) {
    server.middlewares.use((request, response, next) => {
      const match = /^localhost(?::(\d+))?$/i.exec(request.headers.host ?? '');
      if (!match) return next();
      const port = match[1] ? `:${match[1]}` : '';
      response.statusCode = 307;
      response.setHeader('Location', `http://127.0.0.1${port}${request.url ?? '/'}`);
      response.end();
    });
  },
  configurePreviewServer(server) {
    server.middlewares.use((request, response, next) => {
      const match = /^localhost(?::(\d+))?$/i.exec(request.headers.host ?? '');
      if (!match) return next();
      const port = match[1] ? `:${match[1]}` : '';
      response.statusCode = 307;
      response.setHeader('Location', `http://127.0.0.1${port}${request.url ?? '/'}`);
      response.end();
    });
  },
};

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), ['DEV_API_TARGET']);
  const syntheticDataDirectory = fileURLToPath(new URL('../data/synthetic', import.meta.url));
  return {
    plugins: [react(), tailwindcss(), canonicalLocalHostPlugin],
    server: {
      host: '127.0.0.1',
      fs: { allow: [fileURLToPath(new URL('.', import.meta.url)), syntheticDataDirectory] },
      proxy: {
        '/api/v1': {
          target: env.DEV_API_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
    preview: {
      host: '127.0.0.1',
      proxy: {
        '/api/v1': {
          target: env.DEV_API_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
  };
});

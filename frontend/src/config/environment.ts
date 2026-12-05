import { z } from 'zod';
import manifest from '../../package.json';

const httpUrl = z.url({ protocol: /^https?$/ });
const apiBase = z.union([z.string().regex(/^\/(?!\/)[^?#]*$/), httpUrl]);

export const environment = {
  name: import.meta.env.MODE,
  version: manifest.version,
  apiBase: apiBase.parse(import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, ''),
  developmentTools: import.meta.env.DEV
    ? {
        storybook: httpUrl.parse(import.meta.env.VITE_STORYBOOK_URL || 'http://localhost:6006'),
        apiDocs: httpUrl.parse(import.meta.env.VITE_API_DOCS_URL || 'http://localhost:8000/docs'),
      }
    : undefined,
};

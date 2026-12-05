import { z } from 'zod';
import type { paths } from '../generated/schema';
import { apiGet } from './http';

type HealthResponse =
  paths['/api/v1/health']['get']['responses'][200]['content']['application/json'];

const healthSchema: z.ZodType<HealthResponse> = z.object({
  status: z.literal('healthy'),
  service: z.literal('CHIETA Data Lab API'),
  version: z.literal('0.2.0'),
  environment: z.enum(['development', 'test', 'staging', 'production']),
});

export function getHealth(signal?: AbortSignal) {
  return apiGet('/health', healthSchema, signal);
}

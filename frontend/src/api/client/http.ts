import { z } from 'zod';
import { environment } from '../../config/environment';

const problemSchema = z.object({
  status: z.number().int(),
  code: z.string(),
  traceId: z.string().optional(),
});

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    public readonly traceId?: string,
  ) {
    super(`API request failed (${status})`);
    this.name = 'ApiError';
  }
}

export async function apiGet<Data>(
  path: `/${string}`,
  schema: z.ZodType<Data>,
  signal?: AbortSignal,
): Promise<Data> {
  const timeout = AbortSignal.timeout(5000);
  const response = await fetch(`${environment.apiBase}${path}`, {
    headers: { Accept: 'application/json, application/problem+json' },
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    cache: 'no-store',
  });

  const traceId = response.headers.get('x-request-id') ?? undefined;
  const body: unknown = await response.json().catch(() => undefined);

  if (!response.ok) {
    const problem = problemSchema.safeParse(body);
    throw new ApiError(
      response.status,
      problem.data?.code ?? 'HTTP_ERROR',
      problem.data?.traceId ?? traceId,
    );
  }

  const payload = schema.safeParse(body);
  if (!payload.success) throw new ApiError(response.status, 'INVALID_RESPONSE', traceId);
  return payload.data;
}

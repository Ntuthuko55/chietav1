import { describe, expect, it, vi } from 'vitest';
import { getHealth } from './health';

describe('health API', () => {
  it('validates a successful response', async () => {
    const payload = {
      status: 'healthy',
      service: 'CHIETA Data Lab API',
      version: '0.2.0',
      environment: 'development',
    };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(payload)));
    await expect(getHealth()).resolves.toEqual(payload);
    expect(fetch).toHaveBeenCalledWith(
      '/api/v1/health',
      expect.objectContaining({ cache: 'no-store' }),
    );
  });

  it('retains the API error code and trace identifier', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          Response.json(
            { status: 503, code: 'UNAVAILABLE', traceId: 'lab-check' },
            { status: 503, headers: { 'Content-Type': 'application/problem+json' } },
          ),
        ),
    );
    await expect(getHealth()).rejects.toMatchObject({
      status: 503,
      code: 'UNAVAILABLE',
      traceId: 'lab-check',
    });
  });

  it('rejects an invalid successful response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ status: 'unknown' })));
    await expect(getHealth()).rejects.toMatchObject({ status: 200, code: 'INVALID_RESPONSE' });
  });
});

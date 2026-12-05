import { environment } from '../../config/environment';

export class CatalogueRequestError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'CatalogueRequestError';
  }
}

export interface CatalogueRequestOptions {
  method?: string;
  body?: unknown;
  csrfToken?: string | null;
  headers?: Record<string, string>;
}

export async function catalogueRequest<Data>(
  path: `/${string}`,
  options: CatalogueRequestOptions = {},
): Promise<Data> {
  const response = await fetch(`${environment.apiBase}/catalogue${path}`, {
    method: options.method ?? 'GET',
    credentials: 'include',
    cache: 'no-store',
    headers: {
      Accept: 'application/json, application/problem+json',
      ...(options.body === undefined ? {} : { 'Content-Type': 'application/json' }),
      ...(options.csrfToken ? { 'X-CSRF-Token': options.csrfToken } : {}),
      ...options.headers,
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  return readResponse<Data>(response);
}

export async function uploadCatalogueChunk(
  path: `/${string}`,
  bytes: Blob,
  csrfToken: string | null | undefined,
): Promise<{ chunk_index: number; received: boolean }> {
  const checksum = await crypto.subtle.digest('SHA-256', await bytes.arrayBuffer());
  const digest = [...new Uint8Array(checksum)]
    .map((value) => value.toString(16).padStart(2, '0'))
    .join('');
  const response = await fetch(`${environment.apiBase}/catalogue${path}`, {
    method: 'PUT',
    credentials: 'include',
    cache: 'no-store',
    headers: {
      'Content-Type': 'application/octet-stream',
      'X-Chunk-SHA256': digest,
      ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {}),
    },
    body: bytes,
  });
  return readResponse(response);
}

export async function uploadCatalogueEvidence(
  uploadId: string,
  filename: string,
  file: File,
  csrfToken: string | null | undefined,
): Promise<{ filename: string; file_size: number; scan_status: string; uploaded: boolean }> {
  const query = new URLSearchParams({ filename });
  const response = await fetch(
    `${environment.apiBase}/catalogue/uploads/${encodeURIComponent(uploadId)}/authorisation-evidence?${query}`,
    {
      method: 'POST',
      credentials: 'include',
      cache: 'no-store',
      headers: {
        'Content-Type': 'application/pdf',
        ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {}),
      },
      body: file,
    },
  );
  return readResponse(response);
}

export async function downloadCatalogueEvidence(authorisationId: string): Promise<string> {
  const response = await fetch(
    `${environment.apiBase}/catalogue/authorisations/${encodeURIComponent(authorisationId)}/evidence`,
    { credentials: 'include', cache: 'no-store', headers: { Accept: 'application/pdf' } },
  );
  if (!response.ok) throw new Error('The authorisation evidence could not be downloaded.');
  return URL.createObjectURL(await response.blob());
}

async function readResponse<Data>(response: Response): Promise<Data> {
  if (response.status === 204) return undefined as Data;
  const payload: unknown = await response.json().catch(() => undefined);
  if (!response.ok) {
    const record = typeof payload === 'object' && payload !== null ? payload : {};
    const detail = 'detail' in record ? record.detail : undefined;
    const nested = typeof detail === 'object' && detail !== null ? detail : {};
    const code =
      ('code' in record && typeof record.code === 'string' && record.code) ||
      ('code' in nested && typeof nested.code === 'string' && nested.code) || 'REQUEST_FAILED';
    const message =
      ('message' in nested && typeof nested.message === 'string' && nested.message) ||
      (typeof detail === 'string' && detail) ||
      `The catalogue request could not be completed (${response.status}).`;
    throw new CatalogueRequestError(response.status, code, message);
  }
  if (payload === undefined)
    throw new CatalogueRequestError(response.status, 'INVALID_RESPONSE', 'The catalogue returned an unreadable response. Retry the request.');
  return payload as Data;
}

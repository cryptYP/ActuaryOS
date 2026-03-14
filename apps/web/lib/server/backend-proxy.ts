import type { NextRequest } from 'next/server';
import { NextResponse } from 'next/server';

const BACKEND_URL = process.env.BACKEND_URL ?? 'http://localhost:3001/api';

/**
 * Proxy a request to the Fastify backend and unwrap the envelope.
 *
 * The backend returns { success, data?, error?, timestamp }.
 * - On success: returns `data` directly to the frontend.
 * - On error:   returns `{ error }` with the backend's status code.
 */
export async function proxyToBackend(
  backendPath: string,
  options: {
    method?: string;
    body?: unknown;
    searchParams?: URLSearchParams;
    headers?: Record<string, string>;
  } = {},
): Promise<NextResponse> {
  const { method = 'GET', body, searchParams } = options;
  const qs = searchParams?.toString();
  const url = `${BACKEND_URL}${backendPath}${qs ? `?${qs}` : ''}`;

  try {
    const res = await fetch(url, {
      method,
      headers: {
        ...(body != null ? { 'Content-Type': 'application/json' } : {}),
        'X-User-Id': 'system',
        ...options.headers,
      },
      body: body != null ? JSON.stringify(body) : undefined,
    });

    const envelope = await res.json().catch(() => null);

    if (!res.ok || !envelope?.success) {
      return NextResponse.json(
        { error: envelope?.error ?? res.statusText },
        { status: res.status },
      );
    }

    return NextResponse.json(envelope.data, { status: res.status });
  } catch (err) {
    console.error(`Backend proxy error [${method} ${url}]:`, err);
    return NextResponse.json(
      { error: 'Backend unavailable' },
      { status: 502 },
    );
  }
}

/**
 * Extract search params from a NextRequest.
 */
export function extractSearchParams(req: NextRequest): URLSearchParams {
  return new URL(req.url).searchParams;
}

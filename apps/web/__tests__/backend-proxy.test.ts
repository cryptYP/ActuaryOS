import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

// We test proxyToBackend and extractSearchParams by importing the module
// after mocking fetch globally.

const mockFetch = vi.fn();
vi.stubGlobal('fetch', mockFetch);

// Mock NextResponse.json
const mockJsonResponse = vi.fn();
vi.mock('next/server', () => ({
  NextResponse: {
    json: (data: unknown, init?: { status?: number }) => {
      mockJsonResponse(data, init);
      return { body: data, status: init?.status ?? 200 };
    },
  },
}));

import { proxyToBackend, extractSearchParams } from '../lib/server/backend-proxy';

describe('proxyToBackend', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  // ─── Success Cases ────────────────────────────────────────

  it('unwraps a successful envelope and returns data', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        success: true,
        data: { id: 'pool-1', name: 'Test Pool' },
        timestamp: '2026-01-01T00:00:00Z',
      }),
    });

    const res = await proxyToBackend('/pools/pool-1');

    expect(mockFetch).toHaveBeenCalledOnce();
    expect(mockFetch).toHaveBeenCalledWith(
      'http://localhost:3001/api/pools/pool-1',
      expect.objectContaining({ method: 'GET' }),
    );
    expect(mockJsonResponse).toHaveBeenCalledWith(
      { id: 'pool-1', name: 'Test Pool' },
      { status: 200 },
    );
  });

  it('forwards POST body as JSON', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: { id: 'pool-new' },
        timestamp: '2026-01-01T00:00:00Z',
      }),
    });

    await proxyToBackend('/pools', {
      method: 'POST',
      body: { name: 'New Pool', coverageType: 'FLIGHT_DELAY', maxCoverage: 100000 },
    });

    const [url, opts] = mockFetch.mock.calls[0];
    expect(url).toBe('http://localhost:3001/api/pools');
    expect(opts.method).toBe('POST');
    expect(opts.headers['Content-Type']).toBe('application/json');
    expect(JSON.parse(opts.body)).toEqual({
      name: 'New Pool',
      coverageType: 'FLIGHT_DELAY',
      maxCoverage: 100000,
    });
  });

  it('includes X-User-Id header by default', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ success: true, data: [], timestamp: '' }),
    });

    await proxyToBackend('/pools');

    const [, opts] = mockFetch.mock.calls[0];
    expect(opts.headers['X-User-Id']).toBe('system');
  });

  it('allows overriding headers', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ success: true, data: {}, timestamp: '' }),
    });

    await proxyToBackend('/pools', {
      headers: { 'X-User-Id': 'user-123' },
    });

    const [, opts] = mockFetch.mock.calls[0];
    expect(opts.headers['X-User-Id']).toBe('user-123');
  });

  it('appends search params to URL', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ success: true, data: [], timestamp: '' }),
    });

    const params = new URLSearchParams({ poolId: 'p-1', limit: '10' });
    await proxyToBackend('/claims', { searchParams: params });

    const [url] = mockFetch.mock.calls[0];
    expect(url).toBe('http://localhost:3001/api/claims?poolId=p-1&limit=10');
  });

  it('omits Content-Type header for GET requests without body', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ success: true, data: {}, timestamp: '' }),
    });

    await proxyToBackend('/health');

    const [, opts] = mockFetch.mock.calls[0];
    expect(opts.headers['Content-Type']).toBeUndefined();
    expect(opts.body).toBeUndefined();
  });

  it('returns data as-is from successful 201 response', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: { id: 'q-1', premium: 42.5 },
        timestamp: '',
      }),
    });

    await proxyToBackend('/quotes', { method: 'POST', body: {} });

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { id: 'q-1', premium: 42.5 },
      { status: 201 },
    );
  });

  // ─── Error Handling ───────────────────────────────────────

  it('returns backend error message on 4xx response', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 400,
      statusText: 'Bad Request',
      json: async () => ({
        success: false,
        error: 'Validation error: name is required',
        timestamp: '',
      }),
    });

    await proxyToBackend('/pools', { method: 'POST', body: {} });

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'Validation error: name is required' },
      { status: 400 },
    );
  });

  it('returns backend error message on 404 response', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 404,
      statusText: 'Not Found',
      json: async () => ({
        success: false,
        error: 'Pool not found',
        timestamp: '',
      }),
    });

    await proxyToBackend('/pools/nonexistent');

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'Pool not found' },
      { status: 404 },
    );
  });

  it('returns backend error message on 500 response', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 500,
      statusText: 'Internal Server Error',
      json: async () => ({
        success: false,
        error: 'Internal server error',
        timestamp: '',
      }),
    });

    await proxyToBackend('/pools');

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'Internal server error' },
      { status: 500 },
    );
  });

  it('falls back to statusText when envelope has no error field', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 503,
      statusText: 'Service Unavailable',
      json: async () => ({ success: false }),
    });

    await proxyToBackend('/health');

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'Service Unavailable' },
      { status: 503 },
    );
  });

  it('handles non-JSON error response from backend', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 502,
      statusText: 'Bad Gateway',
      json: async () => { throw new Error('not json'); },
    });

    await proxyToBackend('/pools');

    // envelope is null, falls back to statusText
    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'Bad Gateway' },
      { status: 502 },
    );
  });

  it('handles success:false in a 200 response', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      statusText: 'OK',
      json: async () => ({
        success: false,
        error: 'poolId query parameter required',
        timestamp: '',
      }),
    });

    await proxyToBackend('/claims');

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'poolId query parameter required' },
      { status: 200 },
    );
  });

  it('returns 502 when backend is unreachable (network error)', async () => {
    mockFetch.mockRejectedValueOnce(new Error('ECONNREFUSED'));

    await proxyToBackend('/pools');

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'Backend unavailable' },
      { status: 502 },
    );
  });

  it('returns 502 when fetch throws a TypeError', async () => {
    mockFetch.mockRejectedValueOnce(new TypeError('fetch failed'));

    await proxyToBackend('/pools');

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'Backend unavailable' },
      { status: 502 },
    );
  });

  it('returns 502 when DNS resolution fails', async () => {
    mockFetch.mockRejectedValueOnce(new Error('getaddrinfo ENOTFOUND localhost'));

    await proxyToBackend('/health');

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'Backend unavailable' },
      { status: 502 },
    );
  });

  it('returns 502 when connection times out', async () => {
    mockFetch.mockRejectedValueOnce(new Error('AbortError: signal timed out'));

    await proxyToBackend('/dashboard/summary', {
      searchParams: new URLSearchParams({ poolId: 'p-1' }),
    });

    expect(mockJsonResponse).toHaveBeenCalledWith(
      { error: 'Backend unavailable' },
      { status: 502 },
    );
  });
});

describe('extractSearchParams', () => {
  it('extracts search params from a URL', () => {
    const req = { url: 'http://localhost:3000/api/claims?poolId=p-1&status=active' } as any;
    const params = extractSearchParams(req);
    expect(params.get('poolId')).toBe('p-1');
    expect(params.get('status')).toBe('active');
  });

  it('returns empty params for URL without query string', () => {
    const req = { url: 'http://localhost:3000/api/pools' } as any;
    const params = extractSearchParams(req);
    expect(params.toString()).toBe('');
  });
});

import { describe, it, expect, vi, beforeEach } from 'vitest';

/**
 * Tests for API proxy route data transformations.
 *
 * These test that the proxy routes correctly transform frontend request shapes
 * into backend-compatible request shapes before forwarding.
 *
 * We mock proxyToBackend to capture what each route sends to the backend.
 */

// Track calls to proxyToBackend
const proxyToBackendCalls: Array<{ path: string; options: any }> = [];

vi.mock('@/lib/server/backend-proxy', () => ({
  proxyToBackend: (path: string, options: any = {}) => {
    proxyToBackendCalls.push({ path, options });
    return { body: {}, status: 200 };
  },
  extractSearchParams: (req: { url: string }) => new URL(req.url).searchParams,
}));

// Mock NextResponse for routes that don't use proxyToBackend
vi.mock('next/server', async () => {
  const actual = await vi.importActual<typeof import('next/server')>('next/server');
  return {
    ...actual,
    NextResponse: {
      json: (data: unknown, init?: { status?: number }) => ({
        body: data,
        status: init?.status ?? 200,
        json: async () => data,
      }),
    },
  };
});

function makeRequest(url: string, body?: unknown): any {
  return {
    url: `http://localhost:3000${url}`,
    json: async () => body ?? {},
    headers: new Map(),
  };
}

beforeEach(() => {
  proxyToBackendCalls.length = 0;
});

// ─── Quote Creation Transform ─────────────────────────────

describe('POST /api/quotes — transforms frontend shape to backend schema', () => {
  it('maps requestedPayout to coverageAmount and wraps flight data in inputData', async () => {
    const { POST } = await import('../app/api/quotes/route');
    const req = makeRequest('/api/quotes', {
      poolId: 'pool-abc',
      coverageType: 'FLIGHT_DELAY',
      flightNumber: 'UA 1234',
      airline: 'United Airlines',
      origin: 'SFO',
      destination: 'JFK',
      departureDate: '2026-04-01',
      triggerThresholdMinutes: 45,
      requestedPayout: 500,
    });

    await POST(req);

    expect(proxyToBackendCalls).toHaveLength(1);
    const call = proxyToBackendCalls[0];
    expect(call.path).toBe('/quotes');
    expect(call.options.method).toBe('POST');
    expect(call.options.body).toEqual({
      poolId: 'pool-abc',
      coverageType: 'FLIGHT_DELAY',
      coverageAmount: 500,
      inputData: {
        flightNumber: 'UA 1234',
        airline: 'United Airlines',
        origin: 'SFO',
        destination: 'JFK',
        departureDate: '2026-04-01',
        triggerThresholdMinutes: 45,
        requestedPayout: 500,
      },
    });
  });

  it('defaults coverageType to FLIGHT_DELAY when not provided', async () => {
    const { POST } = await import('../app/api/quotes/route');
    const req = makeRequest('/api/quotes', {
      poolId: 'pool-1',
      requestedPayout: 300,
    });

    await POST(req);

    expect(proxyToBackendCalls[0].options.body.coverageType).toBe('FLIGHT_DELAY');
  });

  it('uses coverageAmount directly when requestedPayout is missing', async () => {
    const { POST } = await import('../app/api/quotes/route');
    const req = makeRequest('/api/quotes', {
      poolId: 'pool-1',
      coverageAmount: 1000,
    });

    await POST(req);

    expect(proxyToBackendCalls[0].options.body.coverageAmount).toBe(1000);
  });
});

// ─── Quote Accept → Policy Issuance ────────────────────────

describe('POST /api/quotes/[id]/accept — maps to POST /policies', () => {
  it('generates startDate and endDate, maps quoteId from URL param', async () => {
    const { POST } = await import('../app/api/quotes/[id]/accept/route');
    const req = makeRequest('/api/quotes/qt-123/accept', {
      policyholderId: 'holder-abc',
    });

    const before = new Date();
    await POST(req, { params: Promise.resolve({ id: 'qt-123' }) });
    const after = new Date();

    expect(proxyToBackendCalls).toHaveLength(1);
    const call = proxyToBackendCalls[0];
    expect(call.path).toBe('/policies');
    expect(call.options.method).toBe('POST');
    expect(call.options.body.quoteId).toBe('qt-123');
    expect(call.options.body.policyholderId).toBe('holder-abc');

    // Verify dates are valid ISO strings within the test window
    const startDate = new Date(call.options.body.startDate);
    const endDate = new Date(call.options.body.endDate);
    expect(startDate.getTime()).toBeGreaterThanOrEqual(before.getTime());
    expect(startDate.getTime()).toBeLessThanOrEqual(after.getTime());
    // endDate should be ~1 year after startDate
    const diffMs = endDate.getTime() - startDate.getTime();
    const oneYearMs = 365 * 24 * 60 * 60 * 1000;
    expect(diffMs).toBeGreaterThanOrEqual(oneYearMs - 1000);
    expect(diffMs).toBeLessThanOrEqual(oneYearMs + 86400000); // leap year tolerance
  });

  it('defaults policyholderId when body is empty', async () => {
    const { POST } = await import('../app/api/quotes/[id]/accept/route');
    // Simulate empty body (json parse fails gracefully)
    const req = {
      url: 'http://localhost:3000/api/quotes/qt-999/accept',
      json: async () => { throw new Error('no body'); },
    } as any;

    await POST(req, { params: Promise.resolve({ id: 'qt-999' }) });

    expect(proxyToBackendCalls[0].options.body.policyholderId).toBe('default-policyholder');
    expect(proxyToBackendCalls[0].options.body.quoteId).toBe('qt-999');
  });
});

// ─── Deposit Transform ─────────────────────────────────────

describe('POST /api/pools/[id]/deposits — injects depositorId', () => {
  it('adds depositorId defaulting to system', async () => {
    const { POST } = await import('../app/api/pools/[id]/deposits/route');
    const req = makeRequest('/api/pools/pool-1/deposits', {
      amount: 10000,
      currency: 'RLUSD',
    });

    await POST(req, { params: Promise.resolve({ id: 'pool-1' }) });

    expect(proxyToBackendCalls).toHaveLength(1);
    const call = proxyToBackendCalls[0];
    expect(call.path).toBe('/pools/pool-1/deposits');
    expect(call.options.body).toEqual({
      amount: 10000,
      depositorId: 'system',
    });
  });

  it('uses provided depositorId when present', async () => {
    const { POST } = await import('../app/api/pools/[id]/deposits/route');
    const req = makeRequest('/api/pools/pool-1/deposits', {
      amount: 5000,
      depositorId: 'user-42',
    });

    await POST(req, { params: Promise.resolve({ id: 'pool-1' }) });

    expect(proxyToBackendCalls[0].options.body.depositorId).toBe('user-42');
  });
});

// ─── Reserve Terminal Quote Transform ──────────────────────

describe('POST /api/reserve/quote — transforms action/notional to backend fields', () => {
  it('maps deploy action to RLUSD→L-BTC', async () => {
    const { POST } = await import('../app/api/reserve/quote/route');
    const req = makeRequest('/api/reserve/quote', {
      poolId: 'pool-1',
      action: 'deploy',
      notional: 50000,
    });

    await POST(req);

    const call = proxyToBackendCalls[0];
    expect(call.path).toBe('/reserve-terminal/quote');
    expect(call.options.body).toEqual({
      poolId: 'pool-1',
      fromAsset: 'RLUSD',
      toAsset: 'L-BTC',
      amount: 50000,
      reason: 'deploy',
    });
  });

  it('maps unwind action to L-BTC→RLUSD', async () => {
    const { POST } = await import('../app/api/reserve/quote/route');
    const req = makeRequest('/api/reserve/quote', {
      poolId: 'pool-2',
      action: 'unwind',
      notional: 20000,
    });

    await POST(req);

    const call = proxyToBackendCalls[0];
    expect(call.options.body).toEqual({
      poolId: 'pool-2',
      fromAsset: 'L-BTC',
      toAsset: 'RLUSD',
      amount: 20000,
      reason: 'unwind',
    });
  });

  it('defaults reason to rebalance when action not provided', async () => {
    const { POST } = await import('../app/api/reserve/quote/route');
    const req = makeRequest('/api/reserve/quote', {
      poolId: 'pool-1',
      amount: 10000,
    });

    await POST(req);

    const call = proxyToBackendCalls[0];
    expect(call.options.body.reason).toBe('rebalance');
    expect(call.options.body.amount).toBe(10000);
  });
});

// ─── Reserve Rebalance Field Mapping ───────────────────────

describe('POST /api/reserve/rebalance — maps rebalanceIntentId to rebalanceId', () => {
  it('maps rebalanceIntentId to rebalanceId', async () => {
    const { POST } = await import('../app/api/reserve/rebalance/route');
    const req = makeRequest('/api/reserve/rebalance', {
      rebalanceIntentId: 'reb-123',
      confirm: true,
    });

    await POST(req);

    expect(proxyToBackendCalls[0].options.body).toEqual({
      rebalanceId: 'reb-123',
    });
  });

  it('falls back to rebalanceId when rebalanceIntentId is missing', async () => {
    const { POST } = await import('../app/api/reserve/rebalance/route');
    const req = makeRequest('/api/reserve/rebalance', {
      rebalanceId: 'reb-456',
    });

    await POST(req);

    expect(proxyToBackendCalls[0].options.body.rebalanceId).toBe('reb-456');
  });
});

// ─── Audit Query Param Mapping ─────────────────────────────

describe('GET /api/audit — maps eventType to action query param', () => {
  it('maps eventType to action and forwards limit/offset', async () => {
    const { GET } = await import('../app/api/audit/route');
    const req = makeRequest('/api/audit?eventType=pool.created&limit=20&offset=0');

    await GET(req);

    expect(proxyToBackendCalls).toHaveLength(1);
    const call = proxyToBackendCalls[0];
    expect(call.path).toBe('/audit');
    const params = call.options.searchParams as URLSearchParams;
    expect(params.get('action')).toBe('pool.created');
    expect(params.get('limit')).toBe('20');
    expect(params.get('offset')).toBe('0');
    // eventType should NOT be forwarded
    expect(params.has('eventType')).toBe(false);
  });

  it('omits action param when eventType is not provided', async () => {
    const { GET } = await import('../app/api/audit/route');
    const req = makeRequest('/api/audit?limit=50');

    await GET(req);

    const params = proxyToBackendCalls[0].options.searchParams as URLSearchParams;
    expect(params.has('action')).toBe(false);
    expect(params.get('limit')).toBe('50');
  });

  it('does not forward entityType (not supported by backend)', async () => {
    const { GET } = await import('../app/api/audit/route');
    const req = makeRequest('/api/audit?entityType=Pool&limit=10');

    await GET(req);

    const params = proxyToBackendCalls[0].options.searchParams as URLSearchParams;
    expect(params.has('entityType')).toBe(false);
  });
});

// ─── Simple Passthrough Routes ─────────────────────────────

describe('passthrough routes forward correctly', () => {
  it('GET /api/health proxies to /health', async () => {
    const { GET } = await import('../app/api/health/route');
    await GET();
    expect(proxyToBackendCalls[0].path).toBe('/health');
  });

  it('GET /api/pools proxies to /pools with search params', async () => {
    const { GET } = await import('../app/api/pools/route');
    const req = makeRequest('/api/pools?status=ACTIVE');
    await GET(req);
    expect(proxyToBackendCalls[0].path).toBe('/pools');
  });

  it('POST /api/pools proxies body to /pools', async () => {
    const { POST } = await import('../app/api/pools/route');
    const req = makeRequest('/api/pools', { name: 'My Pool' });
    await POST(req);
    expect(proxyToBackendCalls[0].path).toBe('/pools');
    expect(proxyToBackendCalls[0].options.body).toEqual({ name: 'My Pool' });
  });

  it('GET /api/pools/[id] proxies to /pools/:id', async () => {
    const { GET } = await import('../app/api/pools/[id]/route');
    const req = makeRequest('/api/pools/pool-abc');
    await GET(req, { params: Promise.resolve({ id: 'pool-abc' }) });
    expect(proxyToBackendCalls[0].path).toBe('/pools/pool-abc');
  });

  it('PATCH /api/pools/[id] proxies to /pools/:id', async () => {
    const { PATCH } = await import('../app/api/pools/[id]/route');
    const req = makeRequest('/api/pools/pool-abc', { status: 'PAUSED' });
    await PATCH(req, { params: Promise.resolve({ id: 'pool-abc' }) });
    expect(proxyToBackendCalls[0].path).toBe('/pools/pool-abc');
    expect(proxyToBackendCalls[0].options.method).toBe('PATCH');
  });

  it('GET /api/pools/[id]/reserves proxies to /pools/:id/reserves', async () => {
    const { GET } = await import('../app/api/pools/[id]/reserves/route');
    const req = makeRequest('/api/pools/pool-abc/reserves');
    await GET(req, { params: Promise.resolve({ id: 'pool-abc' }) });
    expect(proxyToBackendCalls[0].path).toBe('/pools/pool-abc/reserves');
  });

  it('GET /api/quotes/[id] proxies to /quotes/:id', async () => {
    const { GET } = await import('../app/api/quotes/[id]/route');
    const req = makeRequest('/api/quotes/qt-1');
    await GET(req, { params: Promise.resolve({ id: 'qt-1' }) });
    expect(proxyToBackendCalls[0].path).toBe('/quotes/qt-1');
  });

  it('GET /api/claims proxies with search params', async () => {
    const { GET } = await import('../app/api/claims/route');
    const req = makeRequest('/api/claims?poolId=p-1&status=approved');
    await GET(req);
    expect(proxyToBackendCalls[0].path).toBe('/claims');
  });

  it('GET /api/claims/[id] proxies to /claims/:id', async () => {
    const { GET } = await import('../app/api/claims/[id]/route');
    const req = makeRequest('/api/claims/cl-1');
    await GET(req, { params: Promise.resolve({ id: 'cl-1' }) });
    expect(proxyToBackendCalls[0].path).toBe('/claims/cl-1');
  });

  it('POST /api/claims/evaluate proxies body', async () => {
    const { POST } = await import('../app/api/claims/evaluate/route');
    const req = makeRequest('/api/claims/evaluate', {
      triggerId: 'trig-1',
      policyId: 'pol-1',
    });
    await POST(req);
    expect(proxyToBackendCalls[0].options.body).toEqual({
      triggerId: 'trig-1',
      policyId: 'pol-1',
    });
  });

  it('POST /api/payouts proxies body', async () => {
    const { POST } = await import('../app/api/payouts/route');
    const req = makeRequest('/api/payouts', { claimId: 'cl-1' });
    await POST(req);
    expect(proxyToBackendCalls[0].options.body).toEqual({ claimId: 'cl-1' });
  });

  it('GET /api/payouts/[id] proxies to /payouts/:id', async () => {
    const { GET } = await import('../app/api/payouts/[id]/route');
    const req = makeRequest('/api/payouts/po-1');
    await GET(req, { params: Promise.resolve({ id: 'po-1' }) });
    expect(proxyToBackendCalls[0].path).toBe('/payouts/po-1');
  });

  it('GET /api/policies proxies with search params', async () => {
    const { GET } = await import('../app/api/policies/route');
    const req = makeRequest('/api/policies?poolId=p-1');
    await GET(req);
    expect(proxyToBackendCalls[0].path).toBe('/policies');
  });

  it('POST /api/policies proxies body', async () => {
    const { POST } = await import('../app/api/policies/route');
    const req = makeRequest('/api/policies', { quoteId: 'qt-1', policyholderId: 'h-1' });
    await POST(req);
    expect(proxyToBackendCalls[0].options.body).toEqual({
      quoteId: 'qt-1',
      policyholderId: 'h-1',
    });
  });

  it('GET /api/policies/[id] proxies to /policies/:id', async () => {
    const { GET } = await import('../app/api/policies/[id]/route');
    const req = makeRequest('/api/policies/pol-1');
    await GET(req, { params: Promise.resolve({ id: 'pol-1' }) });
    expect(proxyToBackendCalls[0].path).toBe('/policies/pol-1');
  });

  it('POST /api/triggers/ingest proxies body', async () => {
    const { POST } = await import('../app/api/triggers/ingest/route');
    const req = makeRequest('/api/triggers/ingest', {
      poolId: 'p-1',
      eventType: 'flight_delay',
      eventData: { flightNumber: 'UA 100' },
    });
    await POST(req);
    expect(proxyToBackendCalls[0].path).toBe('/triggers/ingest');
  });

  it('GET /api/dashboard/summary proxies with poolId', async () => {
    const { GET } = await import('../app/api/dashboard/summary/route');
    const req = makeRequest('/api/dashboard/summary?poolId=p-1');
    await GET(req);
    expect(proxyToBackendCalls[0].path).toBe('/dashboard/summary');
  });

  it('GET /api/reserve/executions proxies with search params', async () => {
    const { GET } = await import('../app/api/reserve/executions/route');
    const req = makeRequest('/api/reserve/executions?poolId=p-1');
    await GET(req);
    expect(proxyToBackendCalls[0].path).toBe('/reserve-terminal/executions');
  });

  it('GET /api/wallet/session proxies to /wallet/session', async () => {
    const { GET } = await import('../app/api/wallet/session/route');
    await GET();
    expect(proxyToBackendCalls[0].path).toBe('/wallet/session');
  });

  it('POST /api/wallet/session proxies body', async () => {
    const { POST } = await import('../app/api/wallet/session/route');
    const req = makeRequest('/api/wallet/session', {
      provider: 'MOCK',
      address: 'rXXX',
    });
    await POST(req);
    expect(proxyToBackendCalls[0].options.body).toEqual({
      provider: 'MOCK',
      address: 'rXXX',
    });
  });

  it('POST /api/ai/underwrite proxies body', async () => {
    const { POST } = await import('../app/api/ai/underwrite/route');
    const req = makeRequest('/api/ai/underwrite', { quoteId: 'qt-1' });
    await POST(req);
    expect(proxyToBackendCalls[0].options.body).toEqual({ quoteId: 'qt-1' });
  });

  it('POST /api/ai/reserve-memo proxies body', async () => {
    const { POST } = await import('../app/api/ai/reserve-memo/route');
    const req = makeRequest('/api/ai/reserve-memo', { poolId: 'p-1' });
    await POST(req);
    expect(proxyToBackendCalls[0].options.body).toEqual({ poolId: 'p-1' });
  });
});

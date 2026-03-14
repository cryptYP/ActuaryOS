import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

/**
 * Tests for POST /api/triggers/simulate
 *
 * This route is the most complex proxy — it:
 * 1. Transforms frontend shape to backend shape
 * 2. Calls /triggers/simulate on the backend
 * 3. Loops through affected policies to auto-evaluate claims
 * 4. Aggregates results into a single response
 */

const mockFetch = vi.fn();
vi.stubGlobal('fetch', mockFetch);

vi.mock('next/server', () => ({
  NextResponse: {
    json: (data: unknown, init?: { status?: number }) => ({
      _body: data,
      _status: init?.status ?? 200,
      json: async () => data,
    }),
  },
}));

function makeRequest(body: unknown): any {
  return {
    url: 'http://localhost:3000/api/triggers/simulate',
    json: async () => body,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('POST /api/triggers/simulate', () => {
  // ─── Request Transformation ─────────────────────────────

  it('transforms frontend flight data to backend shape', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: {
          triggerEventId: 'trig-1',
          flightNumber: 'UA 1234',
          departureDate: '2026-04-01',
          actualDelayMinutes: 60,
          outcome: 'triggered',
          affectedPolicies: [],
        },
      }),
    });

    const { POST } = await import('../app/api/triggers/simulate/route');
    await POST(makeRequest({
      poolId: 'pool-abc',
      flightNumber: 'UA 1234',
      departureDate: '2026-04-01',
      delayMinutes: 60,
    }));

    // Verify the fetch was called with transformed body
    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, opts] = mockFetch.mock.calls[0];
    expect(url).toContain('/triggers/simulate');
    const sentBody = JSON.parse(opts.body);
    expect(sentBody).toEqual({
      poolId: 'pool-abc',
      eventType: 'flight_delay',
      eventData: {
        flightNumber: 'UA 1234',
        departureDate: '2026-04-01',
        delayMinutes: 60,
      },
    });
  });

  it('sends X-User-Id header to backend', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: { affectedPolicies: [], outcome: 'not_triggered' },
      }),
    });

    const { POST } = await import('../app/api/triggers/simulate/route');
    await POST(makeRequest({ poolId: 'p-1', flightNumber: 'DL 100', departureDate: '2026-01-01', delayMinutes: 10 }));

    const [, opts] = mockFetch.mock.calls[0];
    expect(opts.headers['X-User-Id']).toBe('system');
  });

  // ─── Success with no affected policies ──────────────────

  it('returns result with 0 affected policies when none matched', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: {
          triggerEventId: 'trig-abc',
          flightNumber: 'AA 100',
          departureDate: '2026-05-01',
          actualDelayMinutes: 10,
          outcome: 'not_triggered',
          affectedPolicies: [],
        },
      }),
    });

    const { POST } = await import('../app/api/triggers/simulate/route');
    const res = await POST(makeRequest({
      poolId: 'pool-1',
      flightNumber: 'AA 100',
      departureDate: '2026-05-01',
      delayMinutes: 10,
    }));

    const body = (res as any)._body;
    expect(body.triggerEventId).toBe('trig-abc');
    expect(body.outcome).toBe('not_triggered');
    expect(body.affectedPolicies).toBe(0);
    expect(body.claimsCreated).toBe(0);
    // Only 1 fetch call (no claim evaluations)
    expect(mockFetch).toHaveBeenCalledTimes(1);
  });

  // ─── Success with affected policies and claim auto-evaluation ────

  it('evaluates claims for each affected policy', async () => {
    // Mock trigger simulate response
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: {
          triggerEventId: 'trig-1',
          flightNumber: 'UA 1234',
          departureDate: '2026-04-01',
          actualDelayMinutes: 90,
          outcome: 'triggered',
          affectedPolicies: ['pol-1', 'pol-2', 'pol-3'],
        },
      }),
    });

    // Mock 3 claim evaluation responses
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        status: 201,
        json: async () => ({ success: true, data: { id: 'claim-1' } }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 201,
        json: async () => ({ success: true, data: { id: 'claim-2' } }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 201,
        json: async () => ({ success: true, data: { id: 'claim-3' } }),
      });

    const { POST } = await import('../app/api/triggers/simulate/route');
    const res = await POST(makeRequest({
      poolId: 'pool-1',
      flightNumber: 'UA 1234',
      departureDate: '2026-04-01',
      delayMinutes: 90,
    }));

    const body = (res as any)._body;
    expect(body.affectedPolicies).toBe(3);
    expect(body.claimsCreated).toBe(3);
    expect(body.outcome).toBe('triggered');

    // 1 simulate + 3 evaluate calls
    expect(mockFetch).toHaveBeenCalledTimes(4);

    // Verify each evaluate call sends correct triggerId and policyId
    for (let i = 1; i <= 3; i++) {
      const [evalUrl, evalOpts] = mockFetch.mock.calls[i];
      expect(evalUrl).toContain('/claims/evaluate');
      const evalBody = JSON.parse(evalOpts.body);
      expect(evalBody.policyId).toBe(`pol-${i}`);
      expect(evalBody.triggerId).toBe('trig-1');
    }
  });

  it('counts only successful claim evaluations', async () => {
    // Trigger response with 3 affected policies
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: {
          triggerEventId: 'trig-1',
          outcome: 'triggered',
          affectedPolicies: ['pol-1', 'pol-2', 'pol-3'],
        },
      }),
    });

    // pol-1: success
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({ success: true, data: {} }),
    });
    // pol-2: duplicate claim (409 error)
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 409,
      json: async () => ({ success: false, error: 'Duplicate claim' }),
    });
    // pol-3: success
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({ success: true, data: {} }),
    });

    const { POST } = await import('../app/api/triggers/simulate/route');
    const res = await POST(makeRequest({
      poolId: 'p-1',
      flightNumber: 'UA 1',
      departureDate: '2026-01-01',
      delayMinutes: 60,
    }));

    const body = (res as any)._body;
    expect(body.affectedPolicies).toBe(3);
    expect(body.claimsCreated).toBe(2); // only 2 succeeded
  });

  it('handles claim evaluation network errors gracefully', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: {
          triggerEventId: 'trig-1',
          outcome: 'triggered',
          affectedPolicies: ['pol-1', 'pol-2'],
        },
      }),
    });

    // pol-1: network error
    mockFetch.mockRejectedValueOnce(new Error('ECONNRESET'));
    // pol-2: success
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({ success: true, data: {} }),
    });

    const { POST } = await import('../app/api/triggers/simulate/route');
    const res = await POST(makeRequest({
      poolId: 'p-1',
      flightNumber: 'UA 1',
      departureDate: '2026-01-01',
      delayMinutes: 60,
    }));

    const body = (res as any)._body;
    expect(body.claimsCreated).toBe(1);
    expect(body.affectedPolicies).toBe(2);
  });

  // ─── Backend also returns matchedPolicyIds (alternative field name) ──

  it('handles matchedPolicyIds as alternative to affectedPolicies', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: {
          id: 'trig-2',
          outcome: 'triggered',
          matchedPolicyIds: ['pol-a'],
        },
      }),
    });

    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({ success: true, data: {} }),
    });

    const { POST } = await import('../app/api/triggers/simulate/route');
    const res = await POST(makeRequest({
      poolId: 'p-1',
      flightNumber: 'SW 500',
      departureDate: '2026-03-15',
      delayMinutes: 120,
    }));

    const body = (res as any)._body;
    expect(body.triggerEventId).toBe('trig-2');
    expect(body.claimsCreated).toBe(1);
  });

  // ─── Error Cases ──────────────────────────────────────────

  it('returns backend error when simulate fails with 400', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 400,
      json: async () => ({
        success: false,
        error: 'Validation error: poolId is required',
      }),
    });

    const { POST } = await import('../app/api/triggers/simulate/route');
    const res = await POST(makeRequest({
      flightNumber: 'UA 1',
      departureDate: '2026-01-01',
      delayMinutes: 60,
    }));

    expect((res as any)._status).toBe(400);
    expect((res as any)._body.error).toBe('Validation error: poolId is required');
    // No claim evaluation calls should have been made
    expect(mockFetch).toHaveBeenCalledTimes(1);
  });

  it('returns backend error when simulate fails with 500', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 500,
      statusText: 'Internal Server Error',
      json: async () => ({
        success: false,
        error: 'Internal server error',
      }),
    });

    const { POST } = await import('../app/api/triggers/simulate/route');
    const res = await POST(makeRequest({
      poolId: 'p-1',
      flightNumber: 'UA 1',
      departureDate: '2026-01-01',
      delayMinutes: 60,
    }));

    expect((res as any)._status).toBe(500);
    expect((res as any)._body.error).toBe('Internal server error');
  });

  it('returns 502 when backend is unreachable', async () => {
    mockFetch.mockRejectedValueOnce(new Error('ECONNREFUSED'));

    const { POST } = await import('../app/api/triggers/simulate/route');
    const res = await POST(makeRequest({
      poolId: 'p-1',
      flightNumber: 'UA 1',
      departureDate: '2026-01-01',
      delayMinutes: 60,
    }));

    expect((res as any)._status).toBe(502);
    expect((res as any)._body.error).toBe('Backend unavailable');
  });

  it('handles non-JSON response from backend', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 502,
      statusText: 'Bad Gateway',
      json: async () => { throw new Error('not json'); },
    });

    const { POST } = await import('../app/api/triggers/simulate/route');
    const res = await POST(makeRequest({
      poolId: 'p-1',
      flightNumber: 'UA 1',
      departureDate: '2026-01-01',
      delayMinutes: 60,
    }));

    expect((res as any)._status).toBe(502);
    expect((res as any)._body.error).toBe('Bad Gateway');
  });
});

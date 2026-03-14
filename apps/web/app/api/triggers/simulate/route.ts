import type { NextRequest } from 'next/server';
import { NextResponse } from 'next/server';

const BACKEND_URL = process.env.BACKEND_URL ?? 'http://localhost:3001/api';

/**
 * Simulate a trigger → calls backend /triggers/simulate, then auto-evaluates
 * claims for each affected policy (the frontend branch did this inline).
 */
export async function POST(req: NextRequest) {
  const body = await req.json();

  // Transform frontend shape { flightNumber, departureDate, delayMinutes }
  // to backend shape { poolId, eventType, eventData }
  const backendBody = {
    poolId: body.poolId,
    eventType: 'flight_delay',
    eventData: {
      flightNumber: body.flightNumber,
      departureDate: body.departureDate,
      delayMinutes: body.delayMinutes,
    },
  };

  try {
    // 1. Simulate trigger on backend
    const simRes = await fetch(`${BACKEND_URL}/triggers/simulate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-User-Id': 'system' },
      body: JSON.stringify(backendBody),
    });

    const simEnvelope = await simRes.json().catch(() => null);

    if (!simRes.ok || !simEnvelope?.success) {
      return NextResponse.json(
        { error: simEnvelope?.error ?? simRes.statusText },
        { status: simRes.status },
      );
    }

    const simData = simEnvelope.data;

    // 2. Auto-evaluate claims for affected policies
    const affectedPolicies: string[] = simData.affectedPolicies ?? simData.matchedPolicyIds ?? [];
    let claimsCreated = 0;

    for (const policyId of affectedPolicies) {
      try {
        const evalRes = await fetch(`${BACKEND_URL}/claims/evaluate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-User-Id': 'system' },
          body: JSON.stringify({
            policyId,
            triggerId: simData.triggerEventId ?? simData.id,
          }),
        });
        const evalEnvelope = await evalRes.json().catch(() => null);
        if (evalRes.ok && evalEnvelope?.success) {
          claimsCreated++;
        }
      } catch (claimErr) {
        console.error(`Failed to evaluate claim for policy ${policyId}:`, claimErr);
      }
    }

    return NextResponse.json({
      triggerEventId: simData.triggerEventId ?? simData.id,
      flightNumber: simData.flightNumber ?? body.flightNumber,
      departureDate: simData.departureDate ?? body.departureDate,
      actualDelayMinutes: simData.actualDelayMinutes ?? body.delayMinutes,
      outcome: simData.outcome,
      affectedPolicies: affectedPolicies.length,
      claimsCreated,
    });
  } catch (err) {
    console.error('Trigger simulate proxy error:', err);
    return NextResponse.json({ error: 'Backend unavailable' }, { status: 502 });
  }
}

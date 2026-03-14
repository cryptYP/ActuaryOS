import type { NextRequest } from 'next/server';
import { proxyToBackend } from '@/lib/server/backend-proxy';

export async function POST(req: NextRequest) {
  const body = await req.json();
  return proxyToBackend('/quotes', {
    method: 'POST',
    body: {
      poolId: body.poolId,
      coverageType: body.coverageType ?? 'FLIGHT_DELAY',
      coverageAmount: body.requestedPayout ?? body.coverageAmount,
      inputData: {
        flightNumber: body.flightNumber,
        airline: body.airline,
        origin: body.origin,
        destination: body.destination,
        departureDate: body.departureDate,
        triggerThresholdMinutes: body.triggerThresholdMinutes,
        requestedPayout: body.requestedPayout,
      },
    },
  });
}

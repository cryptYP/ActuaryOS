import type { NextRequest } from 'next/server';
import { proxyToBackend } from '@/lib/server/backend-proxy';

export async function POST(req: NextRequest) {
  const body = await req.json();
  return proxyToBackend('/reserve-terminal/quote', {
    method: 'POST',
    body: {
      poolId: body.poolId,
      fromAsset: body.action === 'unwind' ? 'L-BTC' : 'RLUSD',
      toAsset: body.action === 'unwind' ? 'RLUSD' : 'L-BTC',
      amount: body.notional ?? body.amount,
      reason: body.action ?? 'rebalance',
    },
  });
}

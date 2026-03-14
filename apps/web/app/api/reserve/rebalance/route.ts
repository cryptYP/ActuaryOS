import type { NextRequest } from 'next/server';
import { proxyToBackend } from '@/lib/server/backend-proxy';

export async function POST(req: NextRequest) {
  const body = await req.json();
  return proxyToBackend('/reserve-terminal/rebalance', {
    method: 'POST',
    body: {
      rebalanceId: body.rebalanceIntentId ?? body.rebalanceId,
    },
  });
}

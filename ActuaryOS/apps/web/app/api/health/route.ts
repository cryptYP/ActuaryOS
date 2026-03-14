import { NextResponse } from 'next/server';
import { isLiveXrpl, isLiveAI, isLiveLiquid } from '@actuaryos/config';

export async function GET() {
  return NextResponse.json({
    status: 'ok',
    timestamp: new Date().toISOString(),
    adapters: {
      xrpl: isLiveXrpl() ? 'live' : 'mock',
      liquid: isLiveLiquid() ? 'live' : 'mock',
      ai: isLiveAI() ? 'live' : 'mock',
      events: 'mock',
    },
  });
}

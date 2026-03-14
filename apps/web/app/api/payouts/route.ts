import type { NextRequest } from 'next/server';
import { proxyToBackend } from '@/lib/server/backend-proxy';

export async function POST(req: NextRequest) {
  const body = await req.json();
  return proxyToBackend('/payouts', { method: 'POST', body });
}

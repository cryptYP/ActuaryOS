import type { NextRequest } from 'next/server';
import { proxyToBackend, extractSearchParams } from '@/lib/server/backend-proxy';

export async function GET(req: NextRequest) {
  const incoming = extractSearchParams(req);
  const outgoing = new URLSearchParams();
  if (incoming.get('eventType')) outgoing.set('action', incoming.get('eventType')!);
  if (incoming.get('limit')) outgoing.set('limit', incoming.get('limit')!);
  if (incoming.get('offset')) outgoing.set('offset', incoming.get('offset')!);
  return proxyToBackend('/audit', { searchParams: outgoing });
}

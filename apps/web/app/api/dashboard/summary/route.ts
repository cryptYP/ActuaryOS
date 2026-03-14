import type { NextRequest } from 'next/server';
import { proxyToBackend, extractSearchParams } from '@/lib/server/backend-proxy';

export async function GET(req: NextRequest) {
  return proxyToBackend('/dashboard/summary', {
    searchParams: extractSearchParams(req),
  });
}

import type { NextRequest } from 'next/server';
import { proxyToBackend, extractSearchParams } from '@/lib/server/backend-proxy';

export async function GET(req: NextRequest) {
  return proxyToBackend('/pools', { searchParams: extractSearchParams(req) });
}

export async function POST(req: NextRequest) {
  const body = await req.json();
  return proxyToBackend('/pools', { method: 'POST', body });
}

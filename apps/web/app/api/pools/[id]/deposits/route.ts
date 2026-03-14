import type { NextRequest } from 'next/server';
import { proxyToBackend } from '@/lib/server/backend-proxy';

export async function POST(
  req: NextRequest,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  const body = await req.json();
  return proxyToBackend(`/pools/${id}/deposits`, {
    method: 'POST',
    body: {
      amount: body.amount,
      depositorId: body.depositorId ?? 'system',
    },
  });
}

import type { NextRequest } from 'next/server';
import { proxyToBackend } from '@/lib/server/backend-proxy';

/**
 * Accept a quote → maps to POST /api/policies on our backend (issue policy from quote).
 */
export async function POST(
  req: NextRequest,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  const body = await req.json().catch(() => ({}));
  const now = new Date();
  const endDate = new Date(now);
  endDate.setFullYear(endDate.getFullYear() + 1);
  return proxyToBackend('/policies', {
    method: 'POST',
    body: {
      quoteId: id,
      policyholderId: body.policyholderId ?? 'default-policyholder',
      startDate: now.toISOString(),
      endDate: endDate.toISOString(),
    },
  });
}

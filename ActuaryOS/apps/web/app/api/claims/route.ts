import { NextRequest, NextResponse } from 'next/server';
import { apiHandler, parseSearchParams } from '@/lib/server/api-helpers';
import { getClaimService } from '@/lib/server/services';

export const GET = apiHandler(async (req: NextRequest) => {
  const params = parseSearchParams(req);
  const { ctx, service } = getClaimService();
  const claims = await service.listClaims(ctx, {
    policyId: params.policyId,
    status: params.status,
  });
  return NextResponse.json({ claims, total: claims.length });
});

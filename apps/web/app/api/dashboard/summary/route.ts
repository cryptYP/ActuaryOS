import { NextRequest, NextResponse } from 'next/server';
import { apiHandler, parseSearchParams } from '@/lib/server/api-helpers';
import { getDashboardService } from '@/lib/server/services';

export const GET = apiHandler(async (req: NextRequest) => {
  const params = parseSearchParams(req);
  const { ctx, service } = getDashboardService();
  const summary = await service.getSummary(ctx, params.poolId);
  return NextResponse.json(summary);
});

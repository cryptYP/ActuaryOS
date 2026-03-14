import { NextRequest, NextResponse } from 'next/server';
import { CreatePoolRequestSchema } from '@actuaryos/types';
import { apiHandler, parseSearchParams } from '@/lib/server/api-helpers';
import { getPoolService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = CreatePoolRequestSchema.parse(body);
  const { ctx, service } = getPoolService();
  const pool = await service.create(ctx, {
    ...input,
    orgId: 'default-org',
    createdByUserId: 'system',
  });
  return NextResponse.json(pool, { status: 201 });
});

export const GET = apiHandler(async (req: NextRequest) => {
  const params = parseSearchParams(req);
  const { ctx, service } = getPoolService();
  const pools = await service.list(ctx, {
    orgId: params.orgId,
    status: params.status,
  });
  return NextResponse.json({ pools, total: pools.length });
});

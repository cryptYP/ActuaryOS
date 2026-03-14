import { NextRequest, NextResponse } from 'next/server';
import { CreatePoolRequestSchema } from '@actuaryos/types';
import { organizationRepo, userRepo } from '@actuaryos/data';
import { apiHandler, parseSearchParams } from '@/lib/server/api-helpers';
import { getPoolService } from '@/lib/server/services';
import { getServiceContext } from '@/lib/server/context';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = CreatePoolRequestSchema.parse(body);
  const { ctx, service } = getPoolService();
  const { db } = getServiceContext();

  const orgs = await organizationRepo.list(db);
  if (orgs.length === 0) {
    return NextResponse.json({ error: 'No organization found' }, { status: 500 });
  }
  const orgId = orgs[0]!.id;

  const users = await userRepo.list(db, { orgId });
  const createdByUserId = users.length > 0 ? users[0]!.id : orgId;

  const pool = await service.create(ctx, {
    ...input,
    orgId,
    createdByUserId,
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

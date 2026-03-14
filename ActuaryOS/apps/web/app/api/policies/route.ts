import { NextRequest, NextResponse } from 'next/server';
import { CreatePolicyRequestSchema } from '@actuaryos/types';
import { apiHandler, parseSearchParams } from '@/lib/server/api-helpers';
import { getPolicyService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = CreatePolicyRequestSchema.parse(body);
  const { ctx, service } = getPolicyService();
  const policy = await service.issuePolicy(ctx, input);
  return NextResponse.json(policy, { status: 201 });
});

export const GET = apiHandler(async (req: NextRequest) => {
  const params = parseSearchParams(req);
  const { ctx, service } = getPolicyService();
  const policies = await service.listPolicies(ctx, {
    poolId: params.poolId,
    status: params.status,
    policyholderId: params.policyholderId,
  });
  return NextResponse.json({ policies, total: policies.length });
});

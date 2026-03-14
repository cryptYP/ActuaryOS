import { NextRequest, NextResponse } from 'next/server';
import { apiHandler } from '@/lib/server/api-helpers';
import { getPolicyService } from '@/lib/server/services';

export const GET = apiHandler(
  async (_req: NextRequest, { params }: { params: Promise<{ id: string }> }) => {
    const { id } = await params;
    const { ctx, service } = getPolicyService();
    const policy = await service.getPolicy(ctx, id);
    return NextResponse.json(policy);
  },
) as any;

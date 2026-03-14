import { NextRequest, NextResponse } from 'next/server';
import { apiHandler } from '@/lib/server/api-helpers';
import { getClaimService } from '@/lib/server/services';

export const GET = apiHandler(
  async (_req: NextRequest, { params }: { params: Promise<{ id: string }> }) => {
    const { id } = await params;
    const { ctx, service } = getClaimService();
    const claim = await service.getClaim(ctx, id);
    return NextResponse.json(claim);
  },
) as any;

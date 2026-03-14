import { NextRequest, NextResponse } from 'next/server';
import { apiHandler } from '@/lib/server/api-helpers';
import { getReserveService } from '@/lib/server/services';

export const GET = apiHandler(
  async (_req: NextRequest, { params }: { params: Promise<{ id: string }> }) => {
    const { id } = await params;
    const { ctx, service } = getReserveService();
    const balance = await service.getBalance(ctx, id);
    return NextResponse.json(balance);
  },
) as any;

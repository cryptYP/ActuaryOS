import { NextRequest, NextResponse } from 'next/server';
import { apiHandler } from '@/lib/server/api-helpers';
import { getPoolService } from '@/lib/server/services';

export const GET = apiHandler(
  async (_req: NextRequest, { params }: { params: Promise<{ id: string }> }) => {
    const { id } = await params;
    const { ctx, service } = getPoolService();
    const pool = await service.getById(ctx, id);
    return NextResponse.json(pool);
  },
) as any;

export const PATCH = apiHandler(
  async (req: NextRequest, { params }: { params: Promise<{ id: string }> }) => {
    const { id } = await params;
    const body = await req.json();
    const { ctx, service } = getPoolService();
    const pool = await service.updateStatus(ctx, id, body.status, body.userId);
    return NextResponse.json(pool);
  },
) as any;

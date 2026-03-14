import { NextRequest, NextResponse } from 'next/server';
import { apiHandler } from '@/lib/server/api-helpers';
import { getServiceContext } from '@/lib/server/context';
import { payoutIntentRepo } from '@actuaryos/data';

export const GET = apiHandler(
  async (_req: NextRequest, { params }: { params: Promise<{ id: string }> }) => {
    const { id } = await params;
    const ctx = getServiceContext();
    const payout = await payoutIntentRepo.getById(ctx.db, id);
    if (!payout) {
      return NextResponse.json({ error: 'Payout not found' }, { status: 404 });
    }
    return NextResponse.json(payout);
  },
) as any;

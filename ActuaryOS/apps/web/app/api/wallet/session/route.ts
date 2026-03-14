import { NextRequest, NextResponse } from 'next/server';
import { WalletSessionRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getServiceContext } from '@/lib/server/context';

// In-memory wallet session store for demo
let currentSession: Record<string, unknown> | null = null;

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = WalletSessionRequestSchema.parse(body);

  currentSession = {
    id: crypto.randomUUID(),
    userId: 'demo-user',
    address: input.address,
    providerType: input.providerType,
    network: input.network,
    isActive: true,
    createdAt: new Date(),
    updatedAt: new Date(),
  };

  return NextResponse.json(currentSession, { status: 201 });
});

export const GET = apiHandler(async () => {
  if (!currentSession) {
    return NextResponse.json({ session: null });
  }
  return NextResponse.json(currentSession);
});

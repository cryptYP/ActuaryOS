import { NextResponse } from 'next/server';
import { apiHandler } from '@/lib/server/api-helpers';
import { getServiceContext } from '@/lib/server/context';
import { reserveExecutionRepo } from '@actuaryos/data';

export const GET = apiHandler(async () => {
  const ctx = getServiceContext();
  const executions = await reserveExecutionRepo.list(ctx.db);
  return NextResponse.json({ executions, total: executions.length });
});

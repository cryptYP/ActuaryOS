import { NextResponse } from 'next/server';
import { policyholderRepo } from '@actuaryos/data';
import { apiHandler } from '@/lib/server/api-helpers';
import { getServiceContext } from '@/lib/server/context';

export const GET = apiHandler(async () => {
  const { db } = getServiceContext();
  const policyholders = await policyholderRepo.list(db);
  return NextResponse.json({ policyholders });
});

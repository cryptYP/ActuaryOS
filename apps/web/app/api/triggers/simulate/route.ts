import { NextRequest, NextResponse } from 'next/server';
import { SimulateTriggerRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getTriggerService, getClaimService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = SimulateTriggerRequestSchema.parse(body);
  const { ctx, service } = getTriggerService();
  const result = await service.simulateEvent(ctx, input);

  // Auto-evaluate claims for matched policies
  const claimSvc = getClaimService();
  let claimsCreated = 0;
  for (const policyId of result.matchedPolicyIds) {
    try {
      await claimSvc.service.evaluateClaim(claimSvc.ctx, {
        policyId,
        triggerEventId: result.triggerEvent.id,
      });
      claimsCreated++;
    } catch (_e) {
      // Skip duplicate claims or other errors
    }
  }

  return NextResponse.json({
    triggerEventId: result.triggerEvent.id,
    flightNumber: result.triggerEvent.flightNumber,
    departureDate: result.triggerEvent.departureDate,
    actualDelayMinutes: result.triggerEvent.actualDelayMinutes,
    outcome: result.triggerEvent.outcome,
    affectedPolicies: result.matchedPolicyIds.length,
    claimsCreated,
  });
});

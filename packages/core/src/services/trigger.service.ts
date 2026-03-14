import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes } from '@actuaryos/types';

export class TriggerService {
  constructor(private ctx: ServiceContext) {}

  async simulateTrigger(data: {
    poolId: string;
    eventType: string;
    eventData: Record<string, unknown>;
  }, userId?: string) {
    return this._processTrigger(data, 'simulated', userId);
  }

  async ingestTrigger(data: {
    poolId: string;
    eventType: string;
    eventData: Record<string, unknown>;
  }, userId?: string) {
    return this._processTrigger(data, 'ingested', userId);
  }

  private async _processTrigger(
    data: { poolId: string; eventType: string; eventData: Record<string, unknown> },
    source: 'simulated' | 'ingested',
    userId?: string,
  ) {
    // Find active policies that might be affected
    const activePolicies = await this.ctx.repos.policy.findActivePoliciesByPool(data.poolId);

    const affectedPolicyIds: string[] = [];
    for (const policy of activePolicies) {
      const policyData = policy.policyData as Record<string, unknown>;

      if (data.eventType === 'FLIGHT_DELAY') {
        const eventFlight = data.eventData.flightNumber;
        const policyFlight = policyData.flightNumber;

        if (eventFlight === policyFlight) {
          const delayMinutes = data.eventData.delayMinutes as number ?? 0;
          const threshold = (policyData.delayThresholdMinutes as number) ?? 60;

          if (delayMinutes >= threshold) {
            affectedPolicyIds.push(policy.id);
          }
        }
      }
    }

    const outcome = affectedPolicyIds.length > 0 ? 'TRIGGERED' : 'NOT_TRIGGERED';
    const triggerId = generateId(idPrefixes.trigger);

    const trigger = await this.ctx.repos.claims.createTrigger({
      id: triggerId,
      poolId: data.poolId,
      eventType: data.eventType,
      eventData: data.eventData,
      outcome,
      affectedPolicies: affectedPolicyIds,
      source,
    });

    const auditAction = source === 'simulated' ? 'TRIGGER_SIMULATED' : 'TRIGGER_INGESTED';
    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: auditAction,
      entityType: 'TriggerEvent',
      entityId: triggerId,
      userId,
      metadata: { eventType: data.eventType, outcome, affectedCount: affectedPolicyIds.length },
    });

    return trigger;
  }
}

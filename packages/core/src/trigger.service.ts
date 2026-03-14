// ---------------------------------------------------------------------------
// TriggerService — ingests flight delay events and matches to policies
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import { triggerEventRepo, policyRepo } from '@actuaryos/data';
import { triggerIngested } from '@actuaryos/types';
import type {
  IngestTriggerRequest,
  SimulateTriggerRequest,
  TriggerEvent,
  TriggerOutcome,
} from '@actuaryos/types';
import type { ServiceContext } from './context';

export interface TriggerIngestResult {
  triggerEvent: TriggerEvent;
  matchedPolicyIds: string[];
}

export const TriggerService = {
  /**
   * Ingest a trigger event — find matching active policies and determine outcome.
   */
  async ingestEvent(
    ctx: ServiceContext,
    event: IngestTriggerRequest,
  ): Promise<TriggerIngestResult> {
    const { flightNumber, departureDate, actualDelayMinutes, source, rawDataJson } = event;

    // Determine trigger outcome based on delay
    const outcome: TriggerOutcome = actualDelayMinutes > 0 ? 'triggered' : 'not_triggered';

    // Insert trigger event
    const triggerEvent = await triggerEventRepo.create(ctx.db, {
      id: randomUUID(),
      flightNumber,
      departureDate,
      actualDelayMinutes,
      outcome,
      rawDataJson: rawDataJson ?? {},
      source: source,
    });

    // Find matching active policies for this flight + departure date
    const allPolicies = await policyRepo.list(ctx.db, { status: 'active' });
    const matchedPolicies = allPolicies.filter(
      (p) =>
        (p.flightNumber as string) === flightNumber &&
        (p.departureDate as string) === departureDate,
    );
    const matchedPolicyIds = matchedPolicies.map((p) => p.id as string);

    // Emit event
    const domainTrigger = mapTriggerEvent(triggerEvent);
    await ctx.eventBus.emit(triggerIngested(domainTrigger));

    return {
      triggerEvent: domainTrigger,
      matchedPolicyIds,
    };
  },

  /**
   * Simulate a trigger event for testing/demo — creates a synthetic event
   * and routes through the standard ingest pipeline.
   */
  async simulateEvent(
    ctx: ServiceContext,
    input: SimulateTriggerRequest,
  ): Promise<TriggerIngestResult> {
    return TriggerService.ingestEvent(ctx, {
      flightNumber: input.flightNumber,
      departureDate: input.departureDate,
      actualDelayMinutes: input.delayMinutes,
      source: 'simulation',
      rawDataJson: {
        simulated: true,
        simulatedAt: new Date().toISOString(),
      },
    });
  },
};

// ---------------------------------------------------------------------------
// Mapper
// ---------------------------------------------------------------------------

function mapTriggerEvent(row: Record<string, unknown>): TriggerEvent {
  return {
    id: row.id as string,
    flightNumber: row.flightNumber as string,
    departureDate: row.departureDate as string,
    actualDelayMinutes: Number(row.actualDelayMinutes),
    outcome: row.outcome as TriggerOutcome,
    rawDataJson: (row.rawDataJson ?? {}) as Record<string, unknown>,
    source: row.source as string,
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}

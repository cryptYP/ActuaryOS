// ---------------------------------------------------------------------------
// AuditService — immutable audit trail + auto-logging via EventBus
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import { auditLogRepo } from '@actuaryos/data';
import type { AuditLog, DomainEvent } from '@actuaryos/types';
import type { ServiceContext } from './context';

export const AuditService = {
  /**
   * Write a single audit log entry.
   */
  async log(
    ctx: ServiceContext,
    params: {
      eventType: string;
      entityType: string;
      entityId: string;
      userId?: string | null;
      payload: Record<string, unknown>;
      correlationId?: string;
    },
  ): Promise<AuditLog> {
    const row = await auditLogRepo.create(ctx.db, {
      id: randomUUID(),
      eventType: params.eventType,
      entityType: params.entityType,
      entityId: params.entityId,
      userId: params.userId ?? null,
      payloadJson: params.payload,
      correlationId: params.correlationId ?? randomUUID(),
    });

    return mapAuditLog(row);
  },

  /**
   * Query audit logs with flexible filters.
   */
  async query(
    ctx: ServiceContext,
    filters: {
      eventType?: string;
      entityType?: string;
      entityId?: string;
      correlationId?: string;
      limit?: number;
      offset?: number;
    },
  ): Promise<AuditLog[]> {
    const rows = await auditLogRepo.list(ctx.db, {
      eventType: filters.eventType,
      entityType: filters.entityType,
      entityId: filters.entityId,
      correlationId: filters.correlationId,
    });

    // Apply offset and limit in-memory (repo returns all matching)
    const offset = filters.offset ?? 0;
    const limit = filters.limit ?? 100;
    const sliced = rows.slice(offset, offset + limit);

    return sliced.map(mapAuditLog);
  },

  /**
   * Subscribe to all domain events on the EventBus and auto-log them.
   * Call once at startup to enable automatic audit trail.
   */
  setupEventListener(ctx: ServiceContext): void {
    const handler = async (event: DomainEvent) => {
      try {
        await AuditService.log(ctx, {
          eventType: event.type,
          entityType: event.entityType,
          entityId: event.entityId,
          userId: event.userId,
          payload: event.payload as Record<string, unknown>,
          correlationId: event.correlationId,
        });
      } catch (e) {
        console.error('Failed to write audit log for event:', event.type, e);
      }
    };

    // Use onAll for InMemoryEventBus, fallback to casting for other implementations
    if ('onAll' in ctx.eventBus && typeof (ctx.eventBus as any).onAll === 'function') {
      (ctx.eventBus as any).onAll(handler);
    } else {
      // Fallback: register on all known event types
      ctx.eventBus.on('pool.created' as any, handler);
      ctx.eventBus.on('deposit.confirmed' as any, handler);
      ctx.eventBus.on('quote.generated' as any, handler);
      ctx.eventBus.on('quote.accepted' as any, handler);
      ctx.eventBus.on('policy.issued' as any, handler);
      ctx.eventBus.on('trigger.ingested' as any, handler);
      ctx.eventBus.on('claim.evaluated' as any, handler);
      ctx.eventBus.on('claim.approved' as any, handler);
      ctx.eventBus.on('payout.created' as any, handler);
      ctx.eventBus.on('payout.confirmed' as any, handler);
      ctx.eventBus.on('reserve.quoted' as any, handler);
      ctx.eventBus.on('reserve.executed' as any, handler);
      ctx.eventBus.on('ai.memo.generated' as any, handler);
      ctx.eventBus.on('xrpl.tx.recorded' as any, handler);
    }
  },
};

// ---------------------------------------------------------------------------
// Mapper
// ---------------------------------------------------------------------------

function mapAuditLog(row: Record<string, unknown>): AuditLog {
  return {
    id: row.id as string,
    eventType: row.eventType as string,
    entityType: row.entityType as string,
    entityId: row.entityId as string,
    userId: (row.userId as string) ?? null,
    payloadJson: (row.payloadJson ?? {}) as Record<string, unknown>,
    correlationId: row.correlationId as string,
    createdAt: row.createdAt as Date,
  };
}

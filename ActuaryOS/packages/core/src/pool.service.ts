// ---------------------------------------------------------------------------
// PoolService — pool lifecycle management
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import { poolRepo, reserveAccountRepo } from '@actuaryos/data';
import { poolCreated, createDomainEvent } from '@actuaryos/types';
import type { CreatePoolRequest, Pool, PoolStatus } from '@actuaryos/types';
import type { ServiceContext } from './context';
import { NotFoundError, ValidationError } from './errors';

// Valid pool status transitions
const VALID_TRANSITIONS: Record<string, string[]> = {
  draft: ['active'],
  active: ['paused', 'closed'],
  paused: ['active', 'closed'],
  closed: [],
};

export const PoolService = {
  /**
   * Create a new insurance pool with its reserve account.
   */
  async create(
    ctx: ServiceContext,
    input: CreatePoolRequest & { orgId: string; createdByUserId: string },
  ): Promise<Pool> {
    // Validate slug uniqueness
    const existing = await poolRepo.getBySlug(ctx.db, input.slug);
    if (existing) {
      throw new ValidationError(`Pool with slug "${input.slug}" already exists`);
    }

    const poolId = randomUUID();
    const pool = await poolRepo.create(ctx.db, {
      id: poolId,
      orgId: input.orgId,
      name: input.name,
      slug: input.slug,
      coverageType: input.coverageType,
      currency: input.currency,
      reserveTargetRatio: String(input.reserveTargetRatio),
      reserveMinimum: String(input.reserveMinimum),
      maxExposure: String(input.maxExposure),
      payoutRulesJson: input.payoutRulesJson,
      underwritingConfigJson: input.underwritingConfigJson,
      status: 'active',
      createdByUserId: input.createdByUserId,
    });

    // Create the reserve account for this pool with starter capital
    const starterCapital = '5000000.00';
    await reserveAccountRepo.create(ctx.db, {
      id: randomUUID(),
      poolId: poolId,
      availableBalance: starterCapital,
      lockedBalance: '0',
      totalDeposited: starterCapital,
      totalWithdrawn: '0',
    });

    const domainPool = mapPool(pool);
    await ctx.eventBus.emit(poolCreated(domainPool, input.createdByUserId));

    return domainPool;
  },

  /**
   * Get a pool by ID or throw NotFoundError.
   */
  async getById(ctx: ServiceContext, id: string): Promise<Pool> {
    const pool = await poolRepo.getById(ctx.db, id);
    if (!pool) throw new NotFoundError('Pool', id);
    return mapPool(pool);
  },

  /**
   * List pools with optional filters.
   */
  async list(
    ctx: ServiceContext,
    filters?: { orgId?: string; status?: string },
  ): Promise<Pool[]> {
    const rows = await poolRepo.list(ctx.db, filters);
    return rows.map(mapPool);
  },

  /**
   * Transition pool status with lifecycle validation.
   */
  async updateStatus(
    ctx: ServiceContext,
    id: string,
    newStatus: PoolStatus,
    userId?: string,
  ): Promise<Pool> {
    const pool = await poolRepo.getById(ctx.db, id);
    if (!pool) throw new NotFoundError('Pool', id);

    const currentStatus = pool.status;
    const allowed = VALID_TRANSITIONS[currentStatus] ?? [];
    if (!allowed.includes(newStatus)) {
      throw new ValidationError(
        `Cannot transition pool from "${currentStatus}" to "${newStatus}"`,
      );
    }

    const updated = await poolRepo.updateStatus(ctx.db, id, newStatus);
    const domainPool = mapPool(updated);

    await ctx.eventBus.emit(
      createDomainEvent('pool.created', 'Pool', id, { pool: domainPool }, { userId }),
    );

    return domainPool;
  },
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function mapPool(row: Record<string, unknown>): Pool {
  return {
    id: row.id as string,
    orgId: row.orgId as string,
    name: row.name as string,
    slug: row.slug as string,
    coverageType: row.coverageType as Pool['coverageType'],
    currency: row.currency as string,
    reserveTargetRatio: Number(row.reserveTargetRatio),
    reserveMinimum: Number(row.reserveMinimum),
    maxExposure: Number(row.maxExposure),
    payoutRulesJson: (row.payoutRulesJson ?? {}) as Record<string, unknown>,
    underwritingConfigJson: (row.underwritingConfigJson ?? {}) as Record<string, unknown>,
    status: row.status as Pool['status'],
    createdByUserId: row.createdByUserId as string,
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}

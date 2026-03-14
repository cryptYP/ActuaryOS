// ---------------------------------------------------------------------------
// ActuaryOS — Repository layer (function-based, db as first param)
// ---------------------------------------------------------------------------

import { eq, and, desc } from 'drizzle-orm';
import type { Database } from './db';
import {
  organizations,
  users,
  pools,
  reserveAccounts,
  capitalDeposits,
  policyQuotes,
  policyholders,
  policies,
  claims,
  payoutIntents,
  triggerEvents,
  auditLogs,
  aiRuns,
  chainTransactions,
  reserveRebalanceIntents,
  reserveExecutions,
  reserveSnapshots,
  solvencySnapshots,
  type OrganizationInsert,
  type OrganizationSelect,
  type UserInsert,
  type UserSelect,
  type PoolInsert,
  type PoolSelect,
  type ReserveAccountInsert,
  type ReserveAccountSelect,
  type CapitalDepositInsert,
  type CapitalDepositSelect,
  type PolicyQuoteInsert,
  type PolicyQuoteSelect,
  type PolicyholderInsert,
  type PolicyholderSelect,
  type PolicyInsert,
  type PolicySelect,
  type ClaimInsert,
  type ClaimSelect,
  type PayoutIntentInsert,
  type PayoutIntentSelect,
  type TriggerEventInsert,
  type TriggerEventSelect,
  type AuditLogInsert,
  type AuditLogSelect,
  type AiRunInsert,
  type AiRunSelect,
  type ChainTransactionInsert,
  type ChainTransactionSelect,
  type ReserveRebalanceIntentInsert,
  type ReserveRebalanceIntentSelect,
  type ReserveExecutionInsert,
  type ReserveExecutionSelect,
  type ReserveSnapshotInsert,
  type ReserveSnapshotSelect,
  type SolvencySnapshotInsert,
  type SolvencySnapshotSelect,
} from './schema';

// ---------------------------------------------------------------------------
// organizations
// ---------------------------------------------------------------------------

export const organizationRepo = {
  async create(db: Database, data: OrganizationInsert): Promise<OrganizationSelect> {
    const [row] = await db.insert(organizations).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<OrganizationSelect | undefined> {
    const rows = await db.select().from(organizations).where(eq(organizations.id, id)).limit(1);
    return rows[0];
  },

  async getBySlug(db: Database, slug: string): Promise<OrganizationSelect | undefined> {
    const rows = await db.select().from(organizations).where(eq(organizations.slug, slug)).limit(1);
    return rows[0];
  },

  async list(db: Database): Promise<OrganizationSelect[]> {
    return db.select().from(organizations).orderBy(desc(organizations.createdAt));
  },
};

// ---------------------------------------------------------------------------
// users
// ---------------------------------------------------------------------------

export const userRepo = {
  async create(db: Database, data: UserInsert): Promise<UserSelect> {
    const [row] = await db.insert(users).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<UserSelect | undefined> {
    const rows = await db.select().from(users).where(eq(users.id, id)).limit(1);
    return rows[0];
  },

  async getByEmail(db: Database, email: string): Promise<UserSelect | undefined> {
    const rows = await db.select().from(users).where(eq(users.email, email)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { orgId?: string }): Promise<UserSelect[]> {
    if (filters?.orgId) {
      return db.select().from(users).where(eq(users.orgId, filters.orgId));
    }
    return db.select().from(users);
  },
};

// ---------------------------------------------------------------------------
// pools
// ---------------------------------------------------------------------------

export const poolRepo = {
  async create(db: Database, data: PoolInsert): Promise<PoolSelect> {
    const [row] = await db.insert(pools).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<PoolSelect | undefined> {
    const rows = await db.select().from(pools).where(eq(pools.id, id)).limit(1);
    return rows[0];
  },

  async getBySlug(db: Database, slug: string): Promise<PoolSelect | undefined> {
    const rows = await db.select().from(pools).where(eq(pools.slug, slug)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { orgId?: string; status?: string }): Promise<PoolSelect[]> {
    const conditions = [];
    if (filters?.orgId) conditions.push(eq(pools.orgId, filters.orgId));
    if (filters?.status) conditions.push(eq(pools.status, filters.status as any));

    if (conditions.length > 0) {
      return db.select().from(pools)
        .where(conditions.length === 1 ? conditions[0] : and(...conditions))
        .orderBy(desc(pools.createdAt));
    }
    return db.select().from(pools).orderBy(desc(pools.createdAt));
  },

  async updateStatus(db: Database, id: string, status: string): Promise<PoolSelect> {
    const [row] = await db
      .update(pools)
      .set({ status: status as any, updatedAt: new Date() })
      .where(eq(pools.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// reserveAccounts
// ---------------------------------------------------------------------------

export const reserveAccountRepo = {
  async create(db: Database, data: ReserveAccountInsert): Promise<ReserveAccountSelect> {
    const [row] = await db.insert(reserveAccounts).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<ReserveAccountSelect | undefined> {
    const rows = await db.select().from(reserveAccounts).where(eq(reserveAccounts.id, id)).limit(1);
    return rows[0];
  },

  async getByPoolId(db: Database, poolId: string): Promise<ReserveAccountSelect | undefined> {
    const rows = await db.select().from(reserveAccounts).where(eq(reserveAccounts.poolId, poolId)).limit(1);
    return rows[0];
  },

  async list(db: Database): Promise<ReserveAccountSelect[]> {
    return db.select().from(reserveAccounts);
  },

  async updateBalances(
    db: Database,
    id: string,
    data: Partial<Pick<ReserveAccountSelect, 'availableBalance' | 'lockedBalance' | 'totalDeposited' | 'totalWithdrawn'>>,
  ): Promise<ReserveAccountSelect> {
    const [row] = await db
      .update(reserveAccounts)
      .set({ ...data, updatedAt: new Date() })
      .where(eq(reserveAccounts.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// capitalDeposits
// ---------------------------------------------------------------------------

export const capitalDepositRepo = {
  async create(db: Database, data: CapitalDepositInsert): Promise<CapitalDepositSelect> {
    const [row] = await db.insert(capitalDeposits).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<CapitalDepositSelect | undefined> {
    const rows = await db.select().from(capitalDeposits).where(eq(capitalDeposits.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { poolId?: string; userId?: string }): Promise<CapitalDepositSelect[]> {
    const conditions = [];
    if (filters?.poolId) conditions.push(eq(capitalDeposits.poolId, filters.poolId));
    if (filters?.userId) conditions.push(eq(capitalDeposits.userId, filters.userId));

    if (conditions.length > 0) {
      return db.select().from(capitalDeposits)
        .where(conditions.length === 1 ? conditions[0] : and(...conditions))
        .orderBy(desc(capitalDeposits.createdAt));
    }
    return db.select().from(capitalDeposits).orderBy(desc(capitalDeposits.createdAt));
  },

  async updateStatus(db: Database, id: string, status: string, txHash?: string): Promise<CapitalDepositSelect> {
    const update: Record<string, unknown> = { status, updatedAt: new Date() };
    if (txHash) update.txHash = txHash;
    const [row] = await db.update(capitalDeposits).set(update).where(eq(capitalDeposits.id, id)).returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// policyQuotes
// ---------------------------------------------------------------------------

export const policyQuoteRepo = {
  async create(db: Database, data: PolicyQuoteInsert): Promise<PolicyQuoteSelect> {
    const [row] = await db.insert(policyQuotes).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<PolicyQuoteSelect | undefined> {
    const rows = await db.select().from(policyQuotes).where(eq(policyQuotes.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { poolId?: string; status?: string }): Promise<PolicyQuoteSelect[]> {
    const conditions = [];
    if (filters?.poolId) conditions.push(eq(policyQuotes.poolId, filters.poolId));
    if (filters?.status) conditions.push(eq(policyQuotes.status, filters.status as any));

    if (conditions.length > 0) {
      return db.select().from(policyQuotes)
        .where(conditions.length === 1 ? conditions[0] : and(...conditions))
        .orderBy(desc(policyQuotes.createdAt));
    }
    return db.select().from(policyQuotes).orderBy(desc(policyQuotes.createdAt));
  },

  async updateStatus(db: Database, id: string, status: string): Promise<PolicyQuoteSelect> {
    const [row] = await db
      .update(policyQuotes)
      .set({ status: status as any, updatedAt: new Date() })
      .where(eq(policyQuotes.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// policyholders
// ---------------------------------------------------------------------------

export const policyholderRepo = {
  async create(db: Database, data: PolicyholderInsert): Promise<PolicyholderSelect> {
    const [row] = await db.insert(policyholders).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<PolicyholderSelect | undefined> {
    const rows = await db.select().from(policyholders).where(eq(policyholders.id, id)).limit(1);
    return rows[0];
  },

  async getByEmail(db: Database, email: string): Promise<PolicyholderSelect | undefined> {
    const rows = await db.select().from(policyholders).where(eq(policyholders.email, email)).limit(1);
    return rows[0];
  },

  async list(db: Database): Promise<PolicyholderSelect[]> {
    return db.select().from(policyholders).orderBy(desc(policyholders.createdAt));
  },

  async update(db: Database, id: string, data: Partial<PolicyholderInsert>): Promise<PolicyholderSelect> {
    const [row] = await db
      .update(policyholders)
      .set({ ...data, updatedAt: new Date() })
      .where(eq(policyholders.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// policies
// ---------------------------------------------------------------------------

export const policyRepo = {
  async create(db: Database, data: PolicyInsert): Promise<PolicySelect> {
    const [row] = await db.insert(policies).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<PolicySelect | undefined> {
    const rows = await db.select().from(policies).where(eq(policies.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { poolId?: string; status?: string; policyholderId?: string }): Promise<PolicySelect[]> {
    const conditions = [];
    if (filters?.poolId) conditions.push(eq(policies.poolId, filters.poolId));
    if (filters?.status) conditions.push(eq(policies.status, filters.status as any));
    if (filters?.policyholderId) conditions.push(eq(policies.policyholderId, filters.policyholderId));

    if (conditions.length > 0) {
      return db.select().from(policies)
        .where(conditions.length === 1 ? conditions[0] : and(...conditions))
        .orderBy(desc(policies.createdAt));
    }
    return db.select().from(policies).orderBy(desc(policies.createdAt));
  },

  async updateStatus(db: Database, id: string, status: string): Promise<PolicySelect> {
    const [row] = await db
      .update(policies)
      .set({ status: status as any, updatedAt: new Date() })
      .where(eq(policies.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// claims
// ---------------------------------------------------------------------------

export const claimRepo = {
  async create(db: Database, data: ClaimInsert): Promise<ClaimSelect> {
    const [row] = await db.insert(claims).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<ClaimSelect | undefined> {
    const rows = await db.select().from(claims).where(eq(claims.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { policyId?: string; status?: string }): Promise<ClaimSelect[]> {
    const conditions = [];
    if (filters?.policyId) conditions.push(eq(claims.policyId, filters.policyId));
    if (filters?.status) conditions.push(eq(claims.status, filters.status as any));

    if (conditions.length > 0) {
      return db.select().from(claims)
        .where(conditions.length === 1 ? conditions[0] : and(...conditions))
        .orderBy(desc(claims.createdAt));
    }
    return db.select().from(claims).orderBy(desc(claims.createdAt));
  },

  async updateStatus(db: Database, id: string, status: string): Promise<ClaimSelect> {
    const [row] = await db
      .update(claims)
      .set({ status: status as any, updatedAt: new Date() })
      .where(eq(claims.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// payoutIntents
// ---------------------------------------------------------------------------

export const payoutIntentRepo = {
  async create(db: Database, data: PayoutIntentInsert): Promise<PayoutIntentSelect> {
    const [row] = await db.insert(payoutIntents).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<PayoutIntentSelect | undefined> {
    const rows = await db.select().from(payoutIntents).where(eq(payoutIntents.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { claimId?: string; policyId?: string; status?: string }): Promise<PayoutIntentSelect[]> {
    const conditions = [];
    if (filters?.claimId) conditions.push(eq(payoutIntents.claimId, filters.claimId));
    if (filters?.policyId) conditions.push(eq(payoutIntents.policyId, filters.policyId));
    if (filters?.status) conditions.push(eq(payoutIntents.status, filters.status as any));

    if (conditions.length > 0) {
      return db.select().from(payoutIntents)
        .where(conditions.length === 1 ? conditions[0] : and(...conditions))
        .orderBy(desc(payoutIntents.createdAt));
    }
    return db.select().from(payoutIntents).orderBy(desc(payoutIntents.createdAt));
  },

  async updateStatus(db: Database, id: string, status: string, txHash?: string): Promise<PayoutIntentSelect> {
    const update: Record<string, unknown> = { status: status as any, updatedAt: new Date() };
    if (txHash) update.txHash = txHash;
    const [row] = await db.update(payoutIntents).set(update).where(eq(payoutIntents.id, id)).returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// triggerEvents
// ---------------------------------------------------------------------------

export const triggerEventRepo = {
  async create(db: Database, data: TriggerEventInsert): Promise<TriggerEventSelect> {
    const [row] = await db.insert(triggerEvents).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<TriggerEventSelect | undefined> {
    const rows = await db.select().from(triggerEvents).where(eq(triggerEvents.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { flightNumber?: string }): Promise<TriggerEventSelect[]> {
    if (filters?.flightNumber) {
      return db.select().from(triggerEvents)
        .where(eq(triggerEvents.flightNumber, filters.flightNumber))
        .orderBy(desc(triggerEvents.createdAt));
    }
    return db.select().from(triggerEvents).orderBy(desc(triggerEvents.createdAt));
  },

  async getByFlightAndDate(db: Database, flightNumber: string, departureDate: string): Promise<TriggerEventSelect | undefined> {
    const rows = await db.select().from(triggerEvents)
      .where(and(
        eq(triggerEvents.flightNumber, flightNumber),
        eq(triggerEvents.departureDate, departureDate),
      ))
      .limit(1);
    return rows[0];
  },
};

// ---------------------------------------------------------------------------
// auditLogs
// ---------------------------------------------------------------------------

export const auditLogRepo = {
  async create(db: Database, data: AuditLogInsert): Promise<AuditLogSelect> {
    const [row] = await db.insert(auditLogs).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<AuditLogSelect | undefined> {
    const rows = await db.select().from(auditLogs).where(eq(auditLogs.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { eventType?: string; entityType?: string; entityId?: string; correlationId?: string }): Promise<AuditLogSelect[]> {
    const conditions = [];
    if (filters?.eventType) conditions.push(eq(auditLogs.eventType, filters.eventType));
    if (filters?.entityType) conditions.push(eq(auditLogs.entityType, filters.entityType));
    if (filters?.entityId) conditions.push(eq(auditLogs.entityId, filters.entityId));
    if (filters?.correlationId) conditions.push(eq(auditLogs.correlationId, filters.correlationId));

    if (conditions.length > 0) {
      return db.select().from(auditLogs)
        .where(conditions.length === 1 ? conditions[0] : and(...conditions))
        .orderBy(desc(auditLogs.createdAt));
    }
    return db.select().from(auditLogs).orderBy(desc(auditLogs.createdAt));
  },
};

// ---------------------------------------------------------------------------
// aiRuns
// ---------------------------------------------------------------------------

export const aiRunRepo = {
  async create(db: Database, data: AiRunInsert): Promise<AiRunSelect> {
    const [row] = await db.insert(aiRuns).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<AiRunSelect | undefined> {
    const rows = await db.select().from(aiRuns).where(eq(aiRuns.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { type?: string; status?: string }): Promise<AiRunSelect[]> {
    const conditions = [];
    if (filters?.type) conditions.push(eq(aiRuns.type, filters.type as any));
    if (filters?.status) conditions.push(eq(aiRuns.status, filters.status as any));

    if (conditions.length > 0) {
      return db.select().from(aiRuns)
        .where(conditions.length === 1 ? conditions[0] : and(...conditions))
        .orderBy(desc(aiRuns.createdAt));
    }
    return db.select().from(aiRuns).orderBy(desc(aiRuns.createdAt));
  },

  async update(db: Database, id: string, data: Partial<AiRunInsert>): Promise<AiRunSelect> {
    const [row] = await db
      .update(aiRuns)
      .set({ ...data, updatedAt: new Date() })
      .where(eq(aiRuns.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// chainTransactions
// ---------------------------------------------------------------------------

export const chainTransactionRepo = {
  async create(db: Database, data: ChainTransactionInsert): Promise<ChainTransactionSelect> {
    const [row] = await db.insert(chainTransactions).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<ChainTransactionSelect | undefined> {
    const rows = await db.select().from(chainTransactions).where(eq(chainTransactions.id, id)).limit(1);
    return rows[0];
  },

  async getByTxHash(db: Database, txHash: string): Promise<ChainTransactionSelect | undefined> {
    const rows = await db.select().from(chainTransactions).where(eq(chainTransactions.txHash, txHash)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { status?: string }): Promise<ChainTransactionSelect[]> {
    if (filters?.status) {
      return db.select().from(chainTransactions)
        .where(eq(chainTransactions.status, filters.status))
        .orderBy(desc(chainTransactions.createdAt));
    }
    return db.select().from(chainTransactions).orderBy(desc(chainTransactions.createdAt));
  },

  async updateStatus(db: Database, id: string, status: string): Promise<ChainTransactionSelect> {
    const [row] = await db
      .update(chainTransactions)
      .set({ status, updatedAt: new Date() })
      .where(eq(chainTransactions.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// reserveRebalanceIntents
// ---------------------------------------------------------------------------

export const reserveRebalanceIntentRepo = {
  async create(db: Database, data: ReserveRebalanceIntentInsert): Promise<ReserveRebalanceIntentSelect> {
    const [row] = await db.insert(reserveRebalanceIntents).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<ReserveRebalanceIntentSelect | undefined> {
    const rows = await db.select().from(reserveRebalanceIntents).where(eq(reserveRebalanceIntents.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { poolId?: string; status?: string }): Promise<ReserveRebalanceIntentSelect[]> {
    const conditions = [];
    if (filters?.poolId) conditions.push(eq(reserveRebalanceIntents.poolId, filters.poolId));
    if (filters?.status) conditions.push(eq(reserveRebalanceIntents.status, filters.status as any));

    if (conditions.length > 0) {
      return db.select().from(reserveRebalanceIntents)
        .where(conditions.length === 1 ? conditions[0] : and(...conditions))
        .orderBy(desc(reserveRebalanceIntents.createdAt));
    }
    return db.select().from(reserveRebalanceIntents).orderBy(desc(reserveRebalanceIntents.createdAt));
  },

  async updateStatus(db: Database, id: string, status: string): Promise<ReserveRebalanceIntentSelect> {
    const [row] = await db
      .update(reserveRebalanceIntents)
      .set({ status: status as any, updatedAt: new Date() })
      .where(eq(reserveRebalanceIntents.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// reserveExecutions
// ---------------------------------------------------------------------------

export const reserveExecutionRepo = {
  async create(db: Database, data: ReserveExecutionInsert): Promise<ReserveExecutionSelect> {
    const [row] = await db.insert(reserveExecutions).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<ReserveExecutionSelect | undefined> {
    const rows = await db.select().from(reserveExecutions).where(eq(reserveExecutions.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { rebalanceIntentId?: string }): Promise<ReserveExecutionSelect[]> {
    if (filters?.rebalanceIntentId) {
      return db.select().from(reserveExecutions)
        .where(eq(reserveExecutions.rebalanceIntentId, filters.rebalanceIntentId))
        .orderBy(desc(reserveExecutions.createdAt));
    }
    return db.select().from(reserveExecutions).orderBy(desc(reserveExecutions.createdAt));
  },

  async updateStatus(db: Database, id: string, status: string): Promise<ReserveExecutionSelect> {
    const [row] = await db
      .update(reserveExecutions)
      .set({ status: status as any, updatedAt: new Date() })
      .where(eq(reserveExecutions.id, id))
      .returning();
    return row!;
  },
};

// ---------------------------------------------------------------------------
// reserveSnapshots
// ---------------------------------------------------------------------------

export const reserveSnapshotRepo = {
  async create(db: Database, data: ReserveSnapshotInsert): Promise<ReserveSnapshotSelect> {
    const [row] = await db.insert(reserveSnapshots).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<ReserveSnapshotSelect | undefined> {
    const rows = await db.select().from(reserveSnapshots).where(eq(reserveSnapshots.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { poolId?: string }): Promise<ReserveSnapshotSelect[]> {
    if (filters?.poolId) {
      return db.select().from(reserveSnapshots)
        .where(eq(reserveSnapshots.poolId, filters.poolId))
        .orderBy(desc(reserveSnapshots.timestamp));
    }
    return db.select().from(reserveSnapshots).orderBy(desc(reserveSnapshots.timestamp));
  },
};

// ---------------------------------------------------------------------------
// solvencySnapshots
// ---------------------------------------------------------------------------

export const solvencySnapshotRepo = {
  async create(db: Database, data: SolvencySnapshotInsert): Promise<SolvencySnapshotSelect> {
    const [row] = await db.insert(solvencySnapshots).values(data).returning();
    return row!;
  },

  async getById(db: Database, id: string): Promise<SolvencySnapshotSelect | undefined> {
    const rows = await db.select().from(solvencySnapshots).where(eq(solvencySnapshots.id, id)).limit(1);
    return rows[0];
  },

  async list(db: Database, filters?: { poolId?: string }): Promise<SolvencySnapshotSelect[]> {
    if (filters?.poolId) {
      return db.select().from(solvencySnapshots)
        .where(eq(solvencySnapshots.poolId, filters.poolId))
        .orderBy(desc(solvencySnapshots.timestamp));
    }
    return db.select().from(solvencySnapshots).orderBy(desc(solvencySnapshots.timestamp));
  },
};

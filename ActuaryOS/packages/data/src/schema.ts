// ---------------------------------------------------------------------------
// ActuaryOS — Complete Drizzle ORM Schema (23 tables)
// ---------------------------------------------------------------------------

import {
  pgTable,
  pgEnum,
  uuid,
  varchar,
  text,
  boolean,
  integer,
  numeric,
  timestamp,
  jsonb,
  index,
  uniqueIndex,
} from 'drizzle-orm/pg-core';
import { relations } from 'drizzle-orm';

// ---------------------------------------------------------------------------
// Enums
// ---------------------------------------------------------------------------

export const poolStatusEnum = pgEnum('pool_status', [
  'draft', 'active', 'paused', 'closed',
]);

export const policyStatusEnum = pgEnum('policy_status', [
  'quoted', 'active', 'claimed', 'expired', 'cancelled',
]);

export const quoteStatusEnum = pgEnum('quote_status', [
  'pending', 'accepted', 'declined', 'expired',
]);

export const claimStatusEnum = pgEnum('claim_status', [
  'pending', 'approved', 'declined', 'paid',
]);

export const payoutStatusEnum = pgEnum('payout_status', [
  'created', 'submitted', 'confirmed', 'failed',
]);

export const settlementStatusEnum = pgEnum('settlement_status', [
  'pending', 'settled', 'failed',
]);

export const executionStatusEnum = pgEnum('execution_status', [
  'pending', 'executing', 'completed', 'failed',
]);

export const coverageTypeEnum = pgEnum('coverage_type', [
  'flight_delay', 'weather', 'shipping', 'event_cancellation', 'custom',
]);

export const triggerOutcomeEnum = pgEnum('trigger_outcome', [
  'triggered', 'not_triggered', 'inconclusive',
]);

export const recommendationEnum = pgEnum('recommendation', [
  'approve', 'review', 'decline',
]);

export const confidenceBandEnum = pgEnum('confidence_band', [
  'low', 'medium', 'high',
]);

export const scenarioSeverityEnum = pgEnum('scenario_severity', [
  'normal', 'moderate', 'severe', 'black_swan',
]);

export const aiRunTypeEnum = pgEnum('ai_run_type', [
  'underwriting', 'reserve_memo', 'claims_memo', 'scenario',
]);

export const aiRunStatusEnum = pgEnum('ai_run_status', [
  'pending', 'running', 'completed', 'failed',
]);

export const walletProviderEnum = pgEnum('wallet_provider', [
  'xrpl_testnet', 'xrpl_mainnet', 'demo',
]);

export const userRoleEnum = pgEnum('user_role', [
  'operator', 'provider', 'policyholder', 'analyst', 'admin',
]);

// ---------------------------------------------------------------------------
// Tables
// ---------------------------------------------------------------------------

// 1. organizations
export const organizations = pgTable('organizations', {
  id: uuid('id').primaryKey().defaultRandom(),
  name: varchar('name', { length: 255 }).notNull(),
  slug: varchar('slug', { length: 255 }).notNull().unique(),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 2. users
export const users = pgTable('users', {
  id: uuid('id').primaryKey().defaultRandom(),
  email: varchar('email', { length: 255 }).notNull().unique(),
  name: varchar('name', { length: 255 }).notNull(),
  role: userRoleEnum('role').notNull(),
  orgId: uuid('org_id').notNull().references(() => organizations.id),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 3. pools
export const pools = pgTable('pools', {
  id: uuid('id').primaryKey().defaultRandom(),
  orgId: uuid('org_id').notNull().references(() => organizations.id),
  name: varchar('name', { length: 255 }).notNull(),
  slug: varchar('slug', { length: 255 }).notNull().unique(),
  coverageType: coverageTypeEnum('coverage_type').notNull(),
  currency: varchar('currency', { length: 16 }).notNull().default('RLUSD'),
  reserveTargetRatio: numeric('reserve_target_ratio', { precision: 10, scale: 4 }).notNull(),
  reserveMinimum: numeric('reserve_minimum', { precision: 20, scale: 2 }).notNull(),
  maxExposure: numeric('max_exposure', { precision: 20, scale: 2 }).notNull(),
  payoutRulesJson: jsonb('payout_rules_json').notNull().default({}),
  underwritingConfigJson: jsonb('underwriting_config_json').notNull().default({}),
  status: poolStatusEnum('status').notNull().default('draft'),
  createdByUserId: uuid('created_by_user_id').notNull().references(() => users.id),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
}, (table) => [
  index('pools_org_status_idx').on(table.orgId, table.status),
]);

// 4. reserveAccounts
export const reserveAccounts = pgTable('reserve_accounts', {
  id: uuid('id').primaryKey().defaultRandom(),
  poolId: uuid('pool_id').notNull().references(() => pools.id).unique(),
  availableBalance: numeric('available_balance', { precision: 20, scale: 2 }).notNull().default('0'),
  lockedBalance: numeric('locked_balance', { precision: 20, scale: 2 }).notNull().default('0'),
  totalDeposited: numeric('total_deposited', { precision: 20, scale: 2 }).notNull().default('0'),
  totalWithdrawn: numeric('total_withdrawn', { precision: 20, scale: 2 }).notNull().default('0'),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 5. capitalDeposits
export const capitalDeposits = pgTable('capital_deposits', {
  id: uuid('id').primaryKey().defaultRandom(),
  poolId: uuid('pool_id').notNull().references(() => pools.id),
  userId: uuid('user_id').notNull().references(() => users.id),
  amount: numeric('amount', { precision: 20, scale: 2 }).notNull(),
  currency: varchar('currency', { length: 16 }).notNull(),
  txHash: varchar('tx_hash', { length: 512 }),
  status: varchar('status', { length: 32 }).notNull().default('pending'),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 6. policyQuotes
export const policyQuotes = pgTable('policy_quotes', {
  id: uuid('id').primaryKey().defaultRandom(),
  poolId: uuid('pool_id').notNull().references(() => pools.id),
  coverageType: coverageTypeEnum('coverage_type').notNull(),
  flightNumber: varchar('flight_number', { length: 32 }).notNull(),
  airline: varchar('airline', { length: 128 }).notNull(),
  origin: varchar('origin', { length: 16 }).notNull(),
  destination: varchar('destination', { length: 16 }).notNull(),
  departureDate: varchar('departure_date', { length: 32 }).notNull(),
  triggerThresholdMinutes: integer('trigger_threshold_minutes').notNull(),
  requestedPayout: numeric('requested_payout', { precision: 20, scale: 2 }).notNull(),
  probabilityOfTrigger: numeric('probability_of_trigger', { precision: 10, scale: 6 }).notNull(),
  expectedLoss: numeric('expected_loss', { precision: 20, scale: 2 }).notNull(),
  riskLoad: numeric('risk_load', { precision: 20, scale: 2 }).notNull(),
  expenseLoad: numeric('expense_load', { precision: 20, scale: 2 }).notNull(),
  bufferLoad: numeric('buffer_load', { precision: 20, scale: 2 }).notNull(),
  premium: numeric('premium', { precision: 20, scale: 2 }).notNull(),
  recommendation: recommendationEnum('recommendation').notNull(),
  confidenceBand: confidenceBandEnum('confidence_band').notNull(),
  reserveImpactJson: jsonb('reserve_impact_json').notNull().default({}),
  driversJson: jsonb('drivers_json').notNull().default([]),
  warningsJson: jsonb('warnings_json').notNull().default([]),
  memoMarkdown: text('memo_markdown').notNull().default(''),
  status: quoteStatusEnum('status').notNull().default('pending'),
  expiresAt: timestamp('expires_at', { withTimezone: true }).notNull(),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
}, (table) => [
  index('policy_quotes_pool_status_idx').on(table.poolId, table.status),
]);

// 7. policyholders
export const policyholders = pgTable('policyholders', {
  id: uuid('id').primaryKey().defaultRandom(),
  userId: uuid('user_id').references(() => users.id),
  walletAddress: varchar('wallet_address', { length: 512 }).notNull(),
  name: varchar('name', { length: 255 }).notNull(),
  email: varchar('email', { length: 255 }).notNull(),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 8. policies
export const policies = pgTable('policies', {
  id: uuid('id').primaryKey().defaultRandom(),
  quoteId: uuid('quote_id').notNull().references(() => policyQuotes.id),
  poolId: uuid('pool_id').notNull().references(() => pools.id),
  policyholderId: uuid('policyholder_id').notNull().references(() => policyholders.id),
  flightNumber: varchar('flight_number', { length: 32 }).notNull(),
  airline: varchar('airline', { length: 128 }).notNull(),
  origin: varchar('origin', { length: 16 }).notNull(),
  destination: varchar('destination', { length: 16 }).notNull(),
  departureDate: varchar('departure_date', { length: 32 }).notNull(),
  triggerThresholdMinutes: integer('trigger_threshold_minutes').notNull(),
  payoutAmount: numeric('payout_amount', { precision: 20, scale: 2 }).notNull(),
  premiumPaid: numeric('premium_paid', { precision: 20, scale: 2 }).notNull(),
  status: policyStatusEnum('status').notNull().default('quoted'),
  premiumTxHash: varchar('premium_tx_hash', { length: 512 }),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
}, (table) => [
  index('policies_pool_status_idx').on(table.poolId, table.status),
  index('policies_flight_date_idx').on(table.flightNumber, table.departureDate),
]);

// 9. underwritingDecisions
export const underwritingDecisions = pgTable('underwriting_decisions', {
  id: uuid('id').primaryKey().defaultRandom(),
  quoteId: uuid('quote_id').notNull().references(() => policyQuotes.id),
  recommendation: recommendationEnum('recommendation').notNull(),
  riskFeaturesJson: jsonb('risk_features_json').notNull().default({}),
  memoMarkdown: text('memo_markdown').notNull().default(''),
  aiRunId: uuid('ai_run_id').references(() => aiRuns.id),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 10. triggerEvents
export const triggerEvents = pgTable('trigger_events', {
  id: uuid('id').primaryKey().defaultRandom(),
  flightNumber: varchar('flight_number', { length: 32 }).notNull(),
  departureDate: varchar('departure_date', { length: 32 }).notNull(),
  actualDelayMinutes: integer('actual_delay_minutes').notNull(),
  outcome: triggerOutcomeEnum('outcome').notNull(),
  rawDataJson: jsonb('raw_data_json').notNull().default({}),
  source: varchar('source', { length: 64 }).notNull().default('simulation'),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
}, (table) => [
  index('trigger_events_flight_date_idx').on(table.flightNumber, table.departureDate),
]);

// 11. claims
export const claims = pgTable('claims', {
  id: uuid('id').primaryKey().defaultRandom(),
  policyId: uuid('policy_id').notNull().references(() => policies.id),
  triggerEventId: uuid('trigger_event_id').notNull().references(() => triggerEvents.id),
  triggerMet: boolean('trigger_met').notNull(),
  triggerReason: text('trigger_reason').notNull(),
  payoutAmount: numeric('payout_amount', { precision: 20, scale: 2 }).notNull(),
  status: claimStatusEnum('status').notNull().default('pending'),
  memoMarkdown: text('memo_markdown'),
  aiRunId: uuid('ai_run_id').references(() => aiRuns.id),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
}, (table) => [
  index('claims_policy_idx').on(table.policyId),
  index('claims_status_idx').on(table.status),
]);

// 12. payoutIntents
export const payoutIntents = pgTable('payout_intents', {
  id: uuid('id').primaryKey().defaultRandom(),
  claimId: uuid('claim_id').notNull().references(() => claims.id),
  policyId: uuid('policy_id').notNull().references(() => policies.id),
  toAddress: varchar('to_address', { length: 512 }).notNull(),
  amount: numeric('amount', { precision: 20, scale: 2 }).notNull(),
  currency: varchar('currency', { length: 16 }).notNull(),
  status: payoutStatusEnum('status').notNull().default('created'),
  txHash: varchar('tx_hash', { length: 512 }),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 13. settlementEvents
export const settlementEvents = pgTable('settlement_events', {
  id: uuid('id').primaryKey().defaultRandom(),
  payoutIntentId: uuid('payout_intent_id').notNull().references(() => payoutIntents.id),
  txHash: varchar('tx_hash', { length: 512 }).notNull(),
  ledgerIndex: integer('ledger_index'),
  status: settlementStatusEnum('status').notNull().default('pending'),
  settledAt: timestamp('settled_at', { withTimezone: true }),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 14. reserveRebalanceIntents
export const reserveRebalanceIntents = pgTable('reserve_rebalance_intents', {
  id: uuid('id').primaryKey().defaultRandom(),
  poolId: uuid('pool_id').notNull().references(() => pools.id),
  action: varchar('action', { length: 32 }).notNull(),
  quotedNotional: numeric('quoted_notional', { precision: 20, scale: 2 }).notNull(),
  estimatedCost: numeric('estimated_cost', { precision: 20, scale: 2 }).notNull(),
  estimatedSlippage: numeric('estimated_slippage', { precision: 10, scale: 6 }).notNull(),
  liquidityWarning: boolean('liquidity_warning').notNull().default(false),
  postActionReserveRatio: numeric('post_action_reserve_ratio', { precision: 10, scale: 4 }).notNull(),
  postActionSolvencyBuffer: numeric('post_action_solvency_buffer', { precision: 10, scale: 4 }).notNull(),
  rationale: text('rationale').notNull(),
  status: executionStatusEnum('status').notNull().default('pending'),
  expiresAt: timestamp('expires_at', { withTimezone: true }),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 15. reserveExecutions
export const reserveExecutions = pgTable('reserve_executions', {
  id: uuid('id').primaryKey().defaultRandom(),
  rebalanceIntentId: uuid('rebalance_intent_id').notNull().references(() => reserveRebalanceIntents.id),
  executedNotional: numeric('executed_notional', { precision: 20, scale: 2 }).notNull(),
  actualCost: numeric('actual_cost', { precision: 20, scale: 2 }).notNull(),
  actualSlippage: numeric('actual_slippage', { precision: 10, scale: 6 }).notNull(),
  status: executionStatusEnum('status').notNull().default('pending'),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 16. walletConnections
export const walletConnections = pgTable('wallet_connections', {
  id: uuid('id').primaryKey().defaultRandom(),
  userId: uuid('user_id').notNull().references(() => users.id),
  address: varchar('address', { length: 512 }).notNull(),
  providerType: walletProviderEnum('provider_type').notNull(),
  network: varchar('network', { length: 64 }).notNull(),
  isActive: boolean('is_active').notNull().default(true),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 17. chainTransactions
export const chainTransactions = pgTable('chain_transactions', {
  id: uuid('id').primaryKey().defaultRandom(),
  txHash: varchar('tx_hash', { length: 512 }).notNull(),
  ledgerIndex: integer('ledger_index'),
  fromAddress: varchar('from_address', { length: 512 }).notNull(),
  toAddress: varchar('to_address', { length: 512 }).notNull(),
  amount: numeric('amount', { precision: 20, scale: 2 }).notNull(),
  currency: varchar('currency', { length: 16 }).notNull(),
  issuer: varchar('issuer', { length: 512 }),
  status: varchar('status', { length: 32 }).notNull(),
  memo: text('memo'),
  explorerUrl: varchar('explorer_url', { length: 1024 }).notNull(),
  timestamp: timestamp('timestamp', { withTimezone: true }).notNull(),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
}, (table) => [
  index('chain_transactions_tx_hash_idx').on(table.txHash),
]);

// 18. aiRuns
export const aiRuns = pgTable('ai_runs', {
  id: uuid('id').primaryKey().defaultRandom(),
  type: aiRunTypeEnum('type').notNull(),
  status: aiRunStatusEnum('status').notNull().default('pending'),
  inputJson: jsonb('input_json').notNull().default({}),
  outputJson: jsonb('output_json'),
  provider: varchar('provider', { length: 128 }).notNull(),
  model: varchar('model', { length: 128 }).notNull(),
  tokensUsed: integer('tokens_used'),
  durationMs: integer('duration_ms'),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 19. aiArtifacts
export const aiArtifacts = pgTable('ai_artifacts', {
  id: uuid('id').primaryKey().defaultRandom(),
  aiRunId: uuid('ai_run_id').notNull().references(() => aiRuns.id),
  type: varchar('type', { length: 128 }).notNull(),
  contentMarkdown: text('content_markdown').notNull(),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 20. auditLogs (append-only — no updatedAt)
export const auditLogs = pgTable('audit_logs', {
  id: uuid('id').primaryKey().defaultRandom(),
  eventType: varchar('event_type', { length: 128 }).notNull(),
  entityType: varchar('entity_type', { length: 128 }).notNull(),
  entityId: varchar('entity_id', { length: 255 }).notNull(),
  userId: uuid('user_id').references(() => users.id),
  payloadJson: jsonb('payload_json').notNull().default({}),
  correlationId: varchar('correlation_id', { length: 255 }).notNull(),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
}, (table) => [
  index('audit_logs_event_type_idx').on(table.eventType),
  index('audit_logs_entity_idx').on(table.entityType, table.entityId),
  index('audit_logs_correlation_idx').on(table.correlationId),
  index('audit_logs_created_at_idx').on(table.createdAt),
]);

// 21. scenarioSnapshots
export const scenarioSnapshots = pgTable('scenario_snapshots', {
  id: uuid('id').primaryKey().defaultRandom(),
  poolId: uuid('pool_id').notNull().references(() => pools.id),
  severity: scenarioSeverityEnum('severity').notNull(),
  expectedLoss: numeric('expected_loss', { precision: 20, scale: 2 }).notNull(),
  stressMultiplier: numeric('stress_multiplier', { precision: 10, scale: 4 }).notNull(),
  scenarioDataJson: jsonb('scenario_data_json').notNull().default({}),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 22. reserveSnapshots
export const reserveSnapshots = pgTable('reserve_snapshots', {
  id: uuid('id').primaryKey().defaultRandom(),
  poolId: uuid('pool_id').notNull().references(() => pools.id),
  availableBalance: numeric('available_balance', { precision: 20, scale: 2 }).notNull(),
  lockedBalance: numeric('locked_balance', { precision: 20, scale: 2 }).notNull(),
  reserveSufficiency: numeric('reserve_sufficiency', { precision: 10, scale: 4 }).notNull(),
  timestamp: timestamp('timestamp', { withTimezone: true }).notNull(),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// 23. solvencySnapshots
export const solvencySnapshots = pgTable('solvency_snapshots', {
  id: uuid('id').primaryKey().defaultRandom(),
  poolId: uuid('pool_id').notNull().references(() => pools.id),
  solvencyBuffer: numeric('solvency_buffer', { precision: 10, scale: 4 }).notNull(),
  stressLiabilities: numeric('stress_liabilities', { precision: 20, scale: 2 }).notNull(),
  availableReserves: numeric('available_reserves', { precision: 20, scale: 2 }).notNull(),
  timestamp: timestamp('timestamp', { withTimezone: true }).notNull(),
  createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).notNull().defaultNow(),
});

// ---------------------------------------------------------------------------
// Relations
// ---------------------------------------------------------------------------

export const organizationsRelations = relations(organizations, ({ many }) => ({
  users: many(users),
  pools: many(pools),
}));

export const usersRelations = relations(users, ({ one, many }) => ({
  organization: one(organizations, {
    fields: [users.orgId],
    references: [organizations.id],
  }),
  capitalDeposits: many(capitalDeposits),
  walletConnections: many(walletConnections),
  auditLogs: many(auditLogs),
}));

export const poolsRelations = relations(pools, ({ one, many }) => ({
  organization: one(organizations, {
    fields: [pools.orgId],
    references: [organizations.id],
  }),
  createdByUser: one(users, {
    fields: [pools.createdByUserId],
    references: [users.id],
  }),
  reserveAccount: one(reserveAccounts),
  capitalDeposits: many(capitalDeposits),
  policyQuotes: many(policyQuotes),
  policies: many(policies),
  reserveRebalanceIntents: many(reserveRebalanceIntents),
  scenarioSnapshots: many(scenarioSnapshots),
  reserveSnapshots: many(reserveSnapshots),
  solvencySnapshots: many(solvencySnapshots),
}));

export const reserveAccountsRelations = relations(reserveAccounts, ({ one }) => ({
  pool: one(pools, {
    fields: [reserveAccounts.poolId],
    references: [pools.id],
  }),
}));

export const capitalDepositsRelations = relations(capitalDeposits, ({ one }) => ({
  pool: one(pools, {
    fields: [capitalDeposits.poolId],
    references: [pools.id],
  }),
  user: one(users, {
    fields: [capitalDeposits.userId],
    references: [users.id],
  }),
}));

export const policyQuotesRelations = relations(policyQuotes, ({ one, many }) => ({
  pool: one(pools, {
    fields: [policyQuotes.poolId],
    references: [pools.id],
  }),
  policies: many(policies),
  underwritingDecisions: many(underwritingDecisions),
}));

export const policyholdersRelations = relations(policyholders, ({ one, many }) => ({
  user: one(users, {
    fields: [policyholders.userId],
    references: [users.id],
  }),
  policies: many(policies),
}));

export const policiesRelations = relations(policies, ({ one, many }) => ({
  quote: one(policyQuotes, {
    fields: [policies.quoteId],
    references: [policyQuotes.id],
  }),
  pool: one(pools, {
    fields: [policies.poolId],
    references: [pools.id],
  }),
  policyholder: one(policyholders, {
    fields: [policies.policyholderId],
    references: [policyholders.id],
  }),
  claims: many(claims),
  payoutIntents: many(payoutIntents),
}));

export const underwritingDecisionsRelations = relations(underwritingDecisions, ({ one }) => ({
  quote: one(policyQuotes, {
    fields: [underwritingDecisions.quoteId],
    references: [policyQuotes.id],
  }),
  aiRun: one(aiRuns, {
    fields: [underwritingDecisions.aiRunId],
    references: [aiRuns.id],
  }),
}));

export const triggerEventsRelations = relations(triggerEvents, ({ many }) => ({
  claims: many(claims),
}));

export const claimsRelations = relations(claims, ({ one, many }) => ({
  policy: one(policies, {
    fields: [claims.policyId],
    references: [policies.id],
  }),
  triggerEvent: one(triggerEvents, {
    fields: [claims.triggerEventId],
    references: [triggerEvents.id],
  }),
  aiRun: one(aiRuns, {
    fields: [claims.aiRunId],
    references: [aiRuns.id],
  }),
  payoutIntents: many(payoutIntents),
}));

export const payoutIntentsRelations = relations(payoutIntents, ({ one, many }) => ({
  claim: one(claims, {
    fields: [payoutIntents.claimId],
    references: [claims.id],
  }),
  policy: one(policies, {
    fields: [payoutIntents.policyId],
    references: [policies.id],
  }),
  settlementEvents: many(settlementEvents),
}));

export const settlementEventsRelations = relations(settlementEvents, ({ one }) => ({
  payoutIntent: one(payoutIntents, {
    fields: [settlementEvents.payoutIntentId],
    references: [payoutIntents.id],
  }),
}));

export const reserveRebalanceIntentsRelations = relations(reserveRebalanceIntents, ({ one, many }) => ({
  pool: one(pools, {
    fields: [reserveRebalanceIntents.poolId],
    references: [pools.id],
  }),
  executions: many(reserveExecutions),
}));

export const reserveExecutionsRelations = relations(reserveExecutions, ({ one }) => ({
  rebalanceIntent: one(reserveRebalanceIntents, {
    fields: [reserveExecutions.rebalanceIntentId],
    references: [reserveRebalanceIntents.id],
  }),
}));

export const walletConnectionsRelations = relations(walletConnections, ({ one }) => ({
  user: one(users, {
    fields: [walletConnections.userId],
    references: [users.id],
  }),
}));

export const chainTransactionsRelations = relations(chainTransactions, () => ({}));

export const aiRunsRelations = relations(aiRuns, ({ many }) => ({
  artifacts: many(aiArtifacts),
  underwritingDecisions: many(underwritingDecisions),
  claims: many(claims),
}));

export const aiArtifactsRelations = relations(aiArtifacts, ({ one }) => ({
  aiRun: one(aiRuns, {
    fields: [aiArtifacts.aiRunId],
    references: [aiRuns.id],
  }),
}));

export const auditLogsRelations = relations(auditLogs, ({ one }) => ({
  user: one(users, {
    fields: [auditLogs.userId],
    references: [users.id],
  }),
}));

export const scenarioSnapshotsRelations = relations(scenarioSnapshots, ({ one }) => ({
  pool: one(pools, {
    fields: [scenarioSnapshots.poolId],
    references: [pools.id],
  }),
}));

export const reserveSnapshotsRelations = relations(reserveSnapshots, ({ one }) => ({
  pool: one(pools, {
    fields: [reserveSnapshots.poolId],
    references: [pools.id],
  }),
}));

export const solvencySnapshotsRelations = relations(solvencySnapshots, ({ one }) => ({
  pool: one(pools, {
    fields: [solvencySnapshots.poolId],
    references: [pools.id],
  }),
}));

// ---------------------------------------------------------------------------
// Inferred types for insert / select
// ---------------------------------------------------------------------------

export type OrganizationInsert = typeof organizations.$inferInsert;
export type OrganizationSelect = typeof organizations.$inferSelect;

export type UserInsert = typeof users.$inferInsert;
export type UserSelect = typeof users.$inferSelect;

export type PoolInsert = typeof pools.$inferInsert;
export type PoolSelect = typeof pools.$inferSelect;

export type ReserveAccountInsert = typeof reserveAccounts.$inferInsert;
export type ReserveAccountSelect = typeof reserveAccounts.$inferSelect;

export type CapitalDepositInsert = typeof capitalDeposits.$inferInsert;
export type CapitalDepositSelect = typeof capitalDeposits.$inferSelect;

export type PolicyQuoteInsert = typeof policyQuotes.$inferInsert;
export type PolicyQuoteSelect = typeof policyQuotes.$inferSelect;

export type PolicyholderInsert = typeof policyholders.$inferInsert;
export type PolicyholderSelect = typeof policyholders.$inferSelect;

export type PolicyInsert = typeof policies.$inferInsert;
export type PolicySelect = typeof policies.$inferSelect;

export type UnderwritingDecisionInsert = typeof underwritingDecisions.$inferInsert;
export type UnderwritingDecisionSelect = typeof underwritingDecisions.$inferSelect;

export type TriggerEventInsert = typeof triggerEvents.$inferInsert;
export type TriggerEventSelect = typeof triggerEvents.$inferSelect;

export type ClaimInsert = typeof claims.$inferInsert;
export type ClaimSelect = typeof claims.$inferSelect;

export type PayoutIntentInsert = typeof payoutIntents.$inferInsert;
export type PayoutIntentSelect = typeof payoutIntents.$inferSelect;

export type SettlementEventInsert = typeof settlementEvents.$inferInsert;
export type SettlementEventSelect = typeof settlementEvents.$inferSelect;

export type ReserveRebalanceIntentInsert = typeof reserveRebalanceIntents.$inferInsert;
export type ReserveRebalanceIntentSelect = typeof reserveRebalanceIntents.$inferSelect;

export type ReserveExecutionInsert = typeof reserveExecutions.$inferInsert;
export type ReserveExecutionSelect = typeof reserveExecutions.$inferSelect;

export type WalletConnectionInsert = typeof walletConnections.$inferInsert;
export type WalletConnectionSelect = typeof walletConnections.$inferSelect;

export type ChainTransactionInsert = typeof chainTransactions.$inferInsert;
export type ChainTransactionSelect = typeof chainTransactions.$inferSelect;

export type AiRunInsert = typeof aiRuns.$inferInsert;
export type AiRunSelect = typeof aiRuns.$inferSelect;

export type AiArtifactInsert = typeof aiArtifacts.$inferInsert;
export type AiArtifactSelect = typeof aiArtifacts.$inferSelect;

export type AuditLogInsert = typeof auditLogs.$inferInsert;
export type AuditLogSelect = typeof auditLogs.$inferSelect;

export type ScenarioSnapshotInsert = typeof scenarioSnapshots.$inferInsert;
export type ScenarioSnapshotSelect = typeof scenarioSnapshots.$inferSelect;

export type ReserveSnapshotInsert = typeof reserveSnapshots.$inferInsert;
export type ReserveSnapshotSelect = typeof reserveSnapshots.$inferSelect;

export type SolvencySnapshotInsert = typeof solvencySnapshots.$inferInsert;
export type SolvencySnapshotSelect = typeof solvencySnapshots.$inferSelect;

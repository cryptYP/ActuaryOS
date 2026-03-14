-- CreateEnum
CREATE TYPE "PoolStatus" AS ENUM ('DRAFT', 'ACTIVE', 'PAUSED', 'CLOSED');

-- CreateEnum
CREATE TYPE "PolicyStatus" AS ENUM ('QUOTED', 'ACTIVE', 'EXPIRED', 'CLAIMED', 'CANCELLED');

-- CreateEnum
CREATE TYPE "QuoteStatus" AS ENUM ('PENDING', 'APPROVED', 'DECLINED', 'REVIEW', 'EXPIRED');

-- CreateEnum
CREATE TYPE "ClaimStatus" AS ENUM ('PENDING', 'APPROVED', 'DENIED', 'PAID');

-- CreateEnum
CREATE TYPE "PayoutStatus" AS ENUM ('PENDING', 'SUBMITTED', 'CONFIRMED', 'FAILED');

-- CreateEnum
CREATE TYPE "SettlementStatus" AS ENUM ('PENDING', 'SUBMITTED', 'CONFIRMED', 'FAILED');

-- CreateEnum
CREATE TYPE "ExecutionStatus" AS ENUM ('PENDING', 'SUBMITTED', 'CONFIRMED', 'FAILED');

-- CreateEnum
CREATE TYPE "CoverageType" AS ENUM ('FLIGHT_DELAY', 'PARAMETRIC_WEATHER', 'CROP_YIELD');

-- CreateEnum
CREATE TYPE "AiRunType" AS ENUM ('UNDERWRITING_MEMO', 'RESERVE_MEMO', 'CLAIMS_RATIONALE', 'SCENARIO_NARRATIVE', 'EXTRACTION');

-- CreateEnum
CREATE TYPE "AiRunStatus" AS ENUM ('RUNNING', 'COMPLETED', 'FAILED');

-- CreateEnum
CREATE TYPE "TriggerOutcome" AS ENUM ('TRIGGERED', 'NOT_TRIGGERED', 'INCONCLUSIVE');

-- CreateEnum
CREATE TYPE "WalletProviderType" AS ENUM ('XRPL', 'MOCK');

-- CreateEnum
CREATE TYPE "AuditAction" AS ENUM ('POOL_CREATED', 'POOL_UPDATED', 'DEPOSIT_RECEIVED', 'QUOTE_GENERATED', 'QUOTE_APPROVED', 'QUOTE_DECLINED', 'POLICY_ISSUED', 'TRIGGER_SIMULATED', 'TRIGGER_INGESTED', 'CLAIM_EVALUATED', 'CLAIM_APPROVED', 'CLAIM_DENIED', 'PAYOUT_CREATED', 'PAYOUT_SUBMITTED', 'PAYOUT_CONFIRMED', 'SETTLEMENT_COMPLETED', 'RESERVE_LOCKED', 'RESERVE_RELEASED', 'RESERVE_REBALANCED', 'AI_RUN_COMPLETED', 'WALLET_CONNECTED');

-- CreateTable
CREATE TABLE "Organization" (
    "id" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Organization_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "User" (
    "id" TEXT NOT NULL,
    "orgId" TEXT NOT NULL,
    "email" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "role" TEXT NOT NULL DEFAULT 'viewer',
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "User_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Pool" (
    "id" TEXT NOT NULL,
    "orgId" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "description" TEXT,
    "coverageType" "CoverageType" NOT NULL,
    "status" "PoolStatus" NOT NULL DEFAULT 'DRAFT',
    "maxCoverage" DOUBLE PRECISION NOT NULL,
    "riskLoadPercent" DOUBLE PRECISION NOT NULL DEFAULT 20,
    "expenseLoadPercent" DOUBLE PRECISION NOT NULL DEFAULT 10,
    "bufferLoadPercent" DOUBLE PRECISION NOT NULL DEFAULT 5,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Pool_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ReserveAccount" (
    "id" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "totalDeposits" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "lockedAmount" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "availableAmount" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "outstandingLiabilities" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "ReserveAccount_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "CapitalDeposit" (
    "id" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "reserveId" TEXT NOT NULL,
    "amount" DOUBLE PRECISION NOT NULL,
    "depositorId" TEXT NOT NULL,
    "chainTxId" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "CapitalDeposit_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "PolicyQuote" (
    "id" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "policyholderId" TEXT,
    "coverageType" "CoverageType" NOT NULL,
    "status" "QuoteStatus" NOT NULL DEFAULT 'PENDING',
    "inputData" JSONB NOT NULL,
    "extractedFeatures" JSONB,
    "delayProbability" DOUBLE PRECISION,
    "concentrationScore" DOUBLE PRECISION,
    "expectedLoss" DOUBLE PRECISION,
    "riskLoad" DOUBLE PRECISION,
    "premium" DOUBLE PRECISION,
    "coverageAmount" DOUBLE PRECISION NOT NULL,
    "recommendation" "QuoteStatus",
    "reserveImpact" JSONB,
    "memoId" TEXT,
    "expiresAt" TIMESTAMP(3),
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "PolicyQuote_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Policy" (
    "id" TEXT NOT NULL,
    "quoteId" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "policyholderId" TEXT NOT NULL,
    "coverageType" "CoverageType" NOT NULL,
    "status" "PolicyStatus" NOT NULL DEFAULT 'ACTIVE',
    "premium" DOUBLE PRECISION NOT NULL,
    "coverageAmount" DOUBLE PRECISION NOT NULL,
    "lockedReserve" DOUBLE PRECISION NOT NULL,
    "startDate" TIMESTAMP(3) NOT NULL,
    "endDate" TIMESTAMP(3) NOT NULL,
    "policyData" JSONB NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Policy_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Policyholder" (
    "id" TEXT NOT NULL,
    "userId" TEXT,
    "externalId" TEXT,
    "name" TEXT NOT NULL,
    "email" TEXT,
    "walletAddress" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Policyholder_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "UnderwritingDecision" (
    "id" TEXT NOT NULL,
    "quoteId" TEXT NOT NULL,
    "decision" "QuoteStatus" NOT NULL,
    "reasoning" TEXT NOT NULL,
    "overriddenBy" TEXT,
    "overrideReason" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "UnderwritingDecision_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "TriggerEvent" (
    "id" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "eventType" TEXT NOT NULL,
    "eventData" JSONB NOT NULL,
    "outcome" "TriggerOutcome" NOT NULL,
    "affectedPolicies" JSONB NOT NULL,
    "source" TEXT NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "TriggerEvent_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Claim" (
    "id" TEXT NOT NULL,
    "policyId" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "triggerId" TEXT NOT NULL,
    "status" "ClaimStatus" NOT NULL DEFAULT 'PENDING',
    "claimAmount" DOUBLE PRECISION NOT NULL,
    "approvedAmount" DOUBLE PRECISION,
    "rationale" TEXT,
    "aiRunId" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Claim_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "PayoutIntent" (
    "id" TEXT NOT NULL,
    "claimId" TEXT NOT NULL,
    "policyId" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "amount" DOUBLE PRECISION NOT NULL,
    "recipientAddress" TEXT NOT NULL,
    "status" "PayoutStatus" NOT NULL DEFAULT 'PENDING',
    "chainTxId" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "PayoutIntent_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "SettlementEvent" (
    "id" TEXT NOT NULL,
    "payoutId" TEXT NOT NULL,
    "status" "SettlementStatus" NOT NULL DEFAULT 'PENDING',
    "chainTxHash" TEXT,
    "settledAmount" DOUBLE PRECISION NOT NULL,
    "settledAt" TIMESTAMP(3),
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "SettlementEvent_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ReserveRebalanceIntent" (
    "id" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "fromAsset" TEXT NOT NULL,
    "toAsset" TEXT NOT NULL,
    "amount" DOUBLE PRECISION NOT NULL,
    "reason" TEXT NOT NULL,
    "status" "ExecutionStatus" NOT NULL DEFAULT 'PENDING',
    "liquidQuoteId" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "ReserveRebalanceIntent_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ReserveExecution" (
    "id" TEXT NOT NULL,
    "rebalanceId" TEXT NOT NULL,
    "status" "ExecutionStatus" NOT NULL DEFAULT 'PENDING',
    "executedAmount" DOUBLE PRECISION NOT NULL,
    "slippage" DOUBLE PRECISION,
    "liquidTxId" TEXT,
    "executedAt" TIMESTAMP(3),
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "ReserveExecution_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "WalletConnection" (
    "id" TEXT NOT NULL,
    "userId" TEXT NOT NULL,
    "provider" "WalletProviderType" NOT NULL,
    "address" TEXT NOT NULL,
    "isActive" BOOLEAN NOT NULL DEFAULT true,
    "connectedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "WalletConnection_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ChainTransaction" (
    "id" TEXT NOT NULL,
    "walletId" TEXT,
    "txHash" TEXT NOT NULL,
    "txType" TEXT NOT NULL,
    "fromAddress" TEXT NOT NULL,
    "toAddress" TEXT NOT NULL,
    "amount" DOUBLE PRECISION NOT NULL,
    "currency" TEXT NOT NULL,
    "network" TEXT NOT NULL,
    "status" TEXT NOT NULL,
    "confirmedAt" TIMESTAMP(3),
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "ChainTransaction_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "AiRun" (
    "id" TEXT NOT NULL,
    "type" "AiRunType" NOT NULL,
    "status" "AiRunStatus" NOT NULL DEFAULT 'RUNNING',
    "provider" TEXT NOT NULL,
    "model" TEXT NOT NULL,
    "inputTokens" INTEGER,
    "outputTokens" INTEGER,
    "durationMs" INTEGER,
    "error" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "completedAt" TIMESTAMP(3),

    CONSTRAINT "AiRun_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "AiArtifact" (
    "id" TEXT NOT NULL,
    "aiRunId" TEXT NOT NULL,
    "artifactType" TEXT NOT NULL,
    "content" TEXT NOT NULL,
    "structuredData" JSONB,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "AiArtifact_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "AuditLog" (
    "id" TEXT NOT NULL,
    "action" "AuditAction" NOT NULL,
    "entityType" TEXT NOT NULL,
    "entityId" TEXT NOT NULL,
    "userId" TEXT,
    "metadata" JSONB,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "AuditLog_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ScenarioSnapshot" (
    "id" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "scenarioType" TEXT NOT NULL,
    "multiplier" DOUBLE PRECISION NOT NULL,
    "projectedClaims" DOUBLE PRECISION NOT NULL,
    "projectedPayouts" DOUBLE PRECISION NOT NULL,
    "reserveAfterStress" DOUBLE PRECISION NOT NULL,
    "narrative" TEXT,
    "aiRunId" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "ScenarioSnapshot_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ReserveSnapshot" (
    "id" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "totalDeposits" DOUBLE PRECISION NOT NULL,
    "lockedAmount" DOUBLE PRECISION NOT NULL,
    "availableAmount" DOUBLE PRECISION NOT NULL,
    "outstandingLiabilities" DOUBLE PRECISION NOT NULL,
    "sufficiencyRatio" DOUBLE PRECISION NOT NULL,
    "snapshotAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "ReserveSnapshot_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "SolvencySnapshot" (
    "id" TEXT NOT NULL,
    "poolId" TEXT NOT NULL,
    "availableReserves" DOUBLE PRECISION NOT NULL,
    "stressLiabilities" DOUBLE PRECISION NOT NULL,
    "solvencyBuffer" DOUBLE PRECISION NOT NULL,
    "solvencyRatio" DOUBLE PRECISION NOT NULL,
    "scenario" TEXT NOT NULL,
    "snapshotAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "SolvencySnapshot_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE UNIQUE INDEX "User_email_key" ON "User"("email");

-- CreateIndex
CREATE INDEX "User_orgId_idx" ON "User"("orgId");

-- CreateIndex
CREATE INDEX "Pool_orgId_idx" ON "Pool"("orgId");

-- CreateIndex
CREATE INDEX "Pool_status_idx" ON "Pool"("status");

-- CreateIndex
CREATE UNIQUE INDEX "ReserveAccount_poolId_key" ON "ReserveAccount"("poolId");

-- CreateIndex
CREATE INDEX "CapitalDeposit_poolId_idx" ON "CapitalDeposit"("poolId");

-- CreateIndex
CREATE INDEX "CapitalDeposit_reserveId_idx" ON "CapitalDeposit"("reserveId");

-- CreateIndex
CREATE INDEX "PolicyQuote_poolId_idx" ON "PolicyQuote"("poolId");

-- CreateIndex
CREATE INDEX "PolicyQuote_status_idx" ON "PolicyQuote"("status");

-- CreateIndex
CREATE UNIQUE INDEX "Policy_quoteId_key" ON "Policy"("quoteId");

-- CreateIndex
CREATE INDEX "Policy_poolId_idx" ON "Policy"("poolId");

-- CreateIndex
CREATE INDEX "Policy_policyholderId_idx" ON "Policy"("policyholderId");

-- CreateIndex
CREATE INDEX "Policy_status_idx" ON "Policy"("status");

-- CreateIndex
CREATE INDEX "Policyholder_userId_idx" ON "Policyholder"("userId");

-- CreateIndex
CREATE INDEX "UnderwritingDecision_quoteId_idx" ON "UnderwritingDecision"("quoteId");

-- CreateIndex
CREATE INDEX "TriggerEvent_poolId_idx" ON "TriggerEvent"("poolId");

-- CreateIndex
CREATE INDEX "Claim_policyId_idx" ON "Claim"("policyId");

-- CreateIndex
CREATE INDEX "Claim_poolId_idx" ON "Claim"("poolId");

-- CreateIndex
CREATE INDEX "Claim_status_idx" ON "Claim"("status");

-- CreateIndex
CREATE INDEX "PayoutIntent_claimId_idx" ON "PayoutIntent"("claimId");

-- CreateIndex
CREATE INDEX "PayoutIntent_poolId_idx" ON "PayoutIntent"("poolId");

-- CreateIndex
CREATE INDEX "SettlementEvent_payoutId_idx" ON "SettlementEvent"("payoutId");

-- CreateIndex
CREATE INDEX "ReserveRebalanceIntent_poolId_idx" ON "ReserveRebalanceIntent"("poolId");

-- CreateIndex
CREATE INDEX "ReserveExecution_rebalanceId_idx" ON "ReserveExecution"("rebalanceId");

-- CreateIndex
CREATE INDEX "WalletConnection_userId_idx" ON "WalletConnection"("userId");

-- CreateIndex
CREATE UNIQUE INDEX "ChainTransaction_txHash_key" ON "ChainTransaction"("txHash");

-- CreateIndex
CREATE INDEX "ChainTransaction_walletId_idx" ON "ChainTransaction"("walletId");

-- CreateIndex
CREATE INDEX "ChainTransaction_txHash_idx" ON "ChainTransaction"("txHash");

-- CreateIndex
CREATE INDEX "AiRun_type_idx" ON "AiRun"("type");

-- CreateIndex
CREATE INDEX "AiRun_status_idx" ON "AiRun"("status");

-- CreateIndex
CREATE INDEX "AiArtifact_aiRunId_idx" ON "AiArtifact"("aiRunId");

-- CreateIndex
CREATE INDEX "AuditLog_entityType_entityId_idx" ON "AuditLog"("entityType", "entityId");

-- CreateIndex
CREATE INDEX "AuditLog_action_idx" ON "AuditLog"("action");

-- CreateIndex
CREATE INDEX "AuditLog_userId_idx" ON "AuditLog"("userId");

-- CreateIndex
CREATE INDEX "AuditLog_createdAt_idx" ON "AuditLog"("createdAt");

-- CreateIndex
CREATE INDEX "ScenarioSnapshot_poolId_idx" ON "ScenarioSnapshot"("poolId");

-- CreateIndex
CREATE INDEX "ReserveSnapshot_poolId_idx" ON "ReserveSnapshot"("poolId");

-- CreateIndex
CREATE INDEX "ReserveSnapshot_snapshotAt_idx" ON "ReserveSnapshot"("snapshotAt");

-- CreateIndex
CREATE INDEX "SolvencySnapshot_poolId_idx" ON "SolvencySnapshot"("poolId");

-- CreateIndex
CREATE INDEX "SolvencySnapshot_snapshotAt_idx" ON "SolvencySnapshot"("snapshotAt");

-- AddForeignKey
ALTER TABLE "User" ADD CONSTRAINT "User_orgId_fkey" FOREIGN KEY ("orgId") REFERENCES "Organization"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Pool" ADD CONSTRAINT "Pool_orgId_fkey" FOREIGN KEY ("orgId") REFERENCES "Organization"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ReserveAccount" ADD CONSTRAINT "ReserveAccount_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CapitalDeposit" ADD CONSTRAINT "CapitalDeposit_reserveId_fkey" FOREIGN KEY ("reserveId") REFERENCES "ReserveAccount"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "PolicyQuote" ADD CONSTRAINT "PolicyQuote_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Policy" ADD CONSTRAINT "Policy_quoteId_fkey" FOREIGN KEY ("quoteId") REFERENCES "PolicyQuote"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Policy" ADD CONSTRAINT "Policy_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Policy" ADD CONSTRAINT "Policy_policyholderId_fkey" FOREIGN KEY ("policyholderId") REFERENCES "Policyholder"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "UnderwritingDecision" ADD CONSTRAINT "UnderwritingDecision_quoteId_fkey" FOREIGN KEY ("quoteId") REFERENCES "PolicyQuote"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "TriggerEvent" ADD CONSTRAINT "TriggerEvent_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Claim" ADD CONSTRAINT "Claim_policyId_fkey" FOREIGN KEY ("policyId") REFERENCES "Policy"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Claim" ADD CONSTRAINT "Claim_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Claim" ADD CONSTRAINT "Claim_triggerId_fkey" FOREIGN KEY ("triggerId") REFERENCES "TriggerEvent"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "PayoutIntent" ADD CONSTRAINT "PayoutIntent_claimId_fkey" FOREIGN KEY ("claimId") REFERENCES "Claim"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "PayoutIntent" ADD CONSTRAINT "PayoutIntent_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SettlementEvent" ADD CONSTRAINT "SettlementEvent_payoutId_fkey" FOREIGN KEY ("payoutId") REFERENCES "PayoutIntent"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ReserveRebalanceIntent" ADD CONSTRAINT "ReserveRebalanceIntent_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ReserveExecution" ADD CONSTRAINT "ReserveExecution_rebalanceId_fkey" FOREIGN KEY ("rebalanceId") REFERENCES "ReserveRebalanceIntent"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "WalletConnection" ADD CONSTRAINT "WalletConnection_userId_fkey" FOREIGN KEY ("userId") REFERENCES "User"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ChainTransaction" ADD CONSTRAINT "ChainTransaction_walletId_fkey" FOREIGN KEY ("walletId") REFERENCES "WalletConnection"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "AiArtifact" ADD CONSTRAINT "AiArtifact_aiRunId_fkey" FOREIGN KEY ("aiRunId") REFERENCES "AiRun"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "AuditLog" ADD CONSTRAINT "AuditLog_userId_fkey" FOREIGN KEY ("userId") REFERENCES "User"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ScenarioSnapshot" ADD CONSTRAINT "ScenarioSnapshot_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ReserveSnapshot" ADD CONSTRAINT "ReserveSnapshot_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SolvencySnapshot" ADD CONSTRAINT "SolvencySnapshot_poolId_fkey" FOREIGN KEY ("poolId") REFERENCES "Pool"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

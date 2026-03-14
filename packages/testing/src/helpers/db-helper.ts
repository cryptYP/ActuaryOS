import type { PrismaClient } from '@actuaryos/data';

/**
 * Clean all tables for test isolation.
 * Run this in beforeEach or afterEach.
 */
export async function cleanDatabase(prisma: PrismaClient): Promise<void> {
  const tablenames = [
    'AiArtifact', 'AiRun', 'AuditLog', 'SettlementEvent', 'PayoutIntent',
    'Claim', 'TriggerEvent', 'UnderwritingDecision', 'Policy', 'PolicyQuote',
    'Policyholder', 'ChainTransaction', 'WalletConnection', 'ReserveExecution',
    'ReserveRebalanceIntent', 'SolvencySnapshot', 'ReserveSnapshot',
    'ScenarioSnapshot', 'CapitalDeposit', 'ReserveAccount', 'Pool', 'User', 'Organization',
  ];

  for (const table of tablenames) {
    await (prisma as any)[table[0].toLowerCase() + table.slice(1)]?.deleteMany?.();
  }
}

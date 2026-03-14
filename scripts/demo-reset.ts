/**
 * Truncate all tables and re-seed for a fresh demo.
 * Usage: pnpm tsx scripts/demo-reset.ts
 */
import { PrismaClient } from '@prisma/client';
import { execSync } from 'child_process';

const prisma = new PrismaClient();

async function main() {
  console.log('Resetting database for demo...');

  // Truncate all tables in dependency order
  const tables = [
    'AiArtifact', 'AiRun', 'AuditLog', 'SettlementEvent', 'PayoutIntent',
    'Claim', 'TriggerEvent', 'UnderwritingDecision', 'Policy', 'PolicyQuote',
    'Policyholder', 'ChainTransaction', 'WalletConnection', 'ReserveExecution',
    'ReserveRebalanceIntent', 'SolvencySnapshot', 'ReserveSnapshot',
    'ScenarioSnapshot', 'CapitalDeposit', 'ReserveAccount', 'Pool', 'User', 'Organization',
  ];

  for (const table of tables) {
    const modelName = table[0].toLowerCase() + table.slice(1);
    try {
      await (prisma as any)[modelName].deleteMany();
      console.log(`  Cleared ${table}`);
    } catch {
      // Table might not exist yet
    }
  }

  await prisma.$disconnect();

  console.log('Re-seeding...');
  execSync('pnpm --filter @actuaryos/data prisma db seed', { stdio: 'inherit' });
  console.log('Demo reset complete!');
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});

import { createId } from '@paralleldrive/cuid2';

export function generateId(prefix?: string): string {
  const id = createId();
  return prefix ? `${prefix}_${id}` : id;
}

export const idPrefixes = {
  user: 'usr',
  org: 'org',
  pool: 'pool',
  reserve: 'rsv',
  deposit: 'dep',
  quote: 'qt',
  policy: 'pol',
  policyholder: 'ph',
  underwriting: 'uw',
  trigger: 'trg',
  claim: 'clm',
  payout: 'pay',
  settlement: 'stl',
  rebalance: 'reb',
  execution: 'exe',
  wallet: 'wal',
  chainTx: 'ctx',
  aiRun: 'air',
  aiArtifact: 'art',
  audit: 'aud',
  scenario: 'scn',
  reserveSnap: 'rsn',
  solvencySnap: 'ssn',
} as const;

export type IdPrefix = (typeof idPrefixes)[keyof typeof idPrefixes];

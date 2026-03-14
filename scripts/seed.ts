/**
 * Convenience wrapper that calls the data package's prisma seed.
 * Usage: pnpm tsx scripts/seed.ts
 */
import { execSync } from 'child_process';

console.log('Running database seed...');
execSync('pnpm --filter @actuaryos/data prisma db seed', { stdio: 'inherit' });
console.log('Seed complete!');

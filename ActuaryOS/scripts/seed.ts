// ---------------------------------------------------------------------------
// ActuaryOS — Seed Script Entry Point
// Delegates to the data package seed which populates demo data.
// Usage: pnpm db:seed (or: npx tsx scripts/seed.ts)
// ---------------------------------------------------------------------------
//
// The seed module in @actuaryos/data handles everything:
// - Connects to PostgreSQL via DATABASE_URL
// - Creates organization, users, pool, reserve account
// - Inserts capital deposits, policyholder, quotes, policies
// - Creates trigger event, claim, payout intent
// - Records reserve and solvency snapshots
// - Writes audit log entries
// - Calls process.exit(0) on success or process.exit(1) on failure

import '@actuaryos/data/src/seed';

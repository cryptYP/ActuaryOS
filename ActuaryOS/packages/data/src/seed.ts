// ---------------------------------------------------------------------------
// ActuaryOS — Seed script: populates demo data
// ---------------------------------------------------------------------------

import { getDb } from './db';
import {
  organizations,
  users,
  pools,
  reserveAccounts,
  capitalDeposits,
  policyholders,
  policyQuotes,
  policies,
  triggerEvents,
  claims,
  payoutIntents,
  auditLogs,
  reserveSnapshots,
  solvencySnapshots,
} from './schema';

async function seed() {
  const db = getDb();

  console.log('Seeding ActuaryOS database...\n');

  // ── Organization ──────────────────────────────────────────────────────
  const [org] = await db
    .insert(organizations)
    .values({
      name: 'Parametric Insurance Co',
      slug: 'parametric-insurance-co',
    })
    .returning();
  console.log(`[org] ${org!.name} (${org!.id})`);

  // ── Users ─────────────────────────────────────────────────────────────
  const [operatorUser] = await db
    .insert(users)
    .values({
      email: 'operator@actuaryos.dev',
      name: 'Operator Admin',
      role: 'operator',
      orgId: org!.id,
    })
    .returning();
  console.log(`[user] ${operatorUser!.email} (operator)`);

  const [aliceUser] = await db
    .insert(users)
    .values({
      email: 'alice@example.com',
      name: 'Alice Johnson',
      role: 'policyholder',
      orgId: org!.id,
    })
    .returning();
  console.log(`[user] ${aliceUser!.email} (policyholder)`);

  // ── Pool ──────────────────────────────────────────────────────────────
  const [pool] = await db
    .insert(pools)
    .values({
      orgId: org!.id,
      name: 'Flight Delay Coverage Pool',
      slug: 'flight-delay-coverage',
      coverageType: 'flight_delay',
      currency: 'RLUSD',
      reserveTargetRatio: '1.5000',
      reserveMinimum: '500000.00',
      maxExposure: '25000000.00',
      payoutRulesJson: {
        minDelayMinutes: 30,
        maxPayoutPerPolicy: 2000,
        payoutTiers: [
          { minDelay: 30, maxDelay: 60, payoutPct: 50 },
          { minDelay: 60, maxDelay: 120, payoutPct: 75 },
          { minDelay: 120, maxDelay: null, payoutPct: 100 },
        ],
      },
      underwritingConfigJson: {
        maxProbabilityThreshold: 0.4,
        minPremiumFloor: 5,
        riskLoadMultiplier: 1.3,
        expenseLoadPct: 0.08,
        bufferLoadPct: 0.05,
      },
      status: 'active',
      createdByUserId: operatorUser!.id,
    })
    .returning();
  console.log(`[pool] ${pool!.name} (${pool!.status})`);

  // ── Reserve Account ───────────────────────────────────────────────────
  const [reserve] = await db
    .insert(reserveAccounts)
    .values({
      poolId: pool!.id,
      availableBalance: '10000000.00',
      lockedBalance: '1500000.00',
      totalDeposited: '12500000.00',
      totalWithdrawn: '1000000.00',
    })
    .returning();
  console.log(`[reserve] available=${reserve!.availableBalance} locked=${reserve!.lockedBalance}`);

  // ── Capital Deposits (5 x $2.5M) ────────────────────────────────────────
  const depositValues = [
    { poolId: pool!.id, userId: operatorUser!.id, amount: '2500000.00', currency: 'RLUSD', txHash: 'sim_tx_deposit_001', status: 'confirmed' },
    { poolId: pool!.id, userId: operatorUser!.id, amount: '2500000.00', currency: 'RLUSD', txHash: 'sim_tx_deposit_002', status: 'confirmed' },
    { poolId: pool!.id, userId: operatorUser!.id, amount: '2500000.00', currency: 'RLUSD', txHash: 'sim_tx_deposit_003', status: 'confirmed' },
    { poolId: pool!.id, userId: operatorUser!.id, amount: '2500000.00', currency: 'RLUSD', txHash: 'sim_tx_deposit_004', status: 'confirmed' },
    { poolId: pool!.id, userId: operatorUser!.id, amount: '2500000.00', currency: 'RLUSD', txHash: 'sim_tx_deposit_005', status: 'confirmed' },
  ];
  await db.insert(capitalDeposits).values(depositValues);
  console.log(`[deposits] 5 x $2,500,000 (confirmed)`);

  // ── Policyholder ──────────────────────────────────────────────────────
  const [alice] = await db
    .insert(policyholders)
    .values({
      userId: aliceUser!.id,
      walletAddress: 'rDemoWalletAlice1234567890XRPL',
      name: 'Alice Johnson',
      email: 'alice@example.com',
    })
    .returning();
  console.log(`[policyholder] ${alice!.name} (${alice!.walletAddress})`);

  // ── Policy Quotes ─────────────────────────────────────────────────────
  const now = new Date();
  const oneWeek = new Date(now.getTime() + 7 * 24 * 60 * 60 * 1000);

  const [quote1] = await db
    .insert(policyQuotes)
    .values({
      poolId: pool!.id,
      coverageType: 'flight_delay',
      flightNumber: 'UA100',
      airline: 'United Airlines',
      origin: 'JFK',
      destination: 'LAX',
      departureDate: '2026-03-20',
      triggerThresholdMinutes: 30,
      requestedPayout: '500.00',
      probabilityOfTrigger: '0.120000',
      expectedLoss: '60.00',
      riskLoad: '18.00',
      expenseLoad: '6.24',
      bufferLoad: '4.21',
      premium: '88.45',
      recommendation: 'approve',
      confidenceBand: 'high',
      reserveImpactJson: {
        newExpectedOutstandingLiabilities: 15500,
        reserveSufficiencyBefore: 1.52,
        reserveSufficiencyAfter: 1.48,
        solvencyBufferBefore: 0.35,
        solvencyBufferAfter: 0.33,
      },
      driversJson: ['route_JFK_LAX_historical_delay_rate', 'carrier_united_otp_score'],
      warningsJson: [],
      memoMarkdown: '## Underwriting Memo\n\nUA100 JFK-LAX has a 12% delay probability based on 24-month rolling data. Premium of $88.45 covers expected loss plus 30% risk load. Reserve impact is minimal — solvency buffer drops from 35% to 33%.\n\n**Recommendation: APPROVE**',
      status: 'accepted',
      expiresAt: oneWeek,
    })
    .returning();
  console.log(`[quote] UA100 JFK-LAX — accepted ($88.45 premium)`);

  const [quote2] = await db
    .insert(policyQuotes)
    .values({
      poolId: pool!.id,
      coverageType: 'flight_delay',
      flightNumber: 'DL200',
      airline: 'Delta Air Lines',
      origin: 'SFO',
      destination: 'ORD',
      departureDate: '2026-03-22',
      triggerThresholdMinutes: 30,
      requestedPayout: '750.00',
      probabilityOfTrigger: '0.085000',
      expectedLoss: '63.75',
      riskLoad: '19.13',
      expenseLoad: '6.63',
      bufferLoad: '4.48',
      premium: '93.99',
      recommendation: 'approve',
      confidenceBand: 'medium',
      reserveImpactJson: {
        newExpectedOutstandingLiabilities: 16250,
        reserveSufficiencyBefore: 1.48,
        reserveSufficiencyAfter: 1.43,
        solvencyBufferBefore: 0.33,
        solvencyBufferAfter: 0.30,
      },
      driversJson: ['route_SFO_ORD_weather_correlation', 'carrier_delta_otp_score'],
      warningsJson: ['SFO winter fog advisory may increase delay probability'],
      memoMarkdown: '## Underwriting Memo\n\nDL200 SFO-ORD shows 8.5% trigger probability. Note: SFO fog advisory in effect — monitor for re-evaluation.\n\n**Recommendation: APPROVE**',
      status: 'pending',
      expiresAt: oneWeek,
    })
    .returning();
  console.log(`[quote] DL200 SFO-ORD — pending ($93.99 premium)`);

  // ── Policies ──────────────────────────────────────────────────────────
  const [policy1] = await db
    .insert(policies)
    .values({
      quoteId: quote1!.id,
      poolId: pool!.id,
      policyholderId: alice!.id,
      flightNumber: 'UA100',
      airline: 'United Airlines',
      origin: 'JFK',
      destination: 'LAX',
      departureDate: '2026-03-20',
      triggerThresholdMinutes: 30,
      payoutAmount: '500.00',
      premiumPaid: '88.45',
      status: 'active',
      premiumTxHash: 'sim_tx_premium_001',
    })
    .returning();
  console.log(`[policy] UA100 JFK-LAX — active (payout $500)`);

  const [policy2] = await db
    .insert(policies)
    .values({
      quoteId: quote2!.id,
      poolId: pool!.id,
      policyholderId: alice!.id,
      flightNumber: 'DL200',
      airline: 'Delta Air Lines',
      origin: 'SFO',
      destination: 'ORD',
      departureDate: '2026-03-22',
      triggerThresholdMinutes: 30,
      payoutAmount: '750.00',
      premiumPaid: '93.99',
      status: 'active',
      premiumTxHash: 'sim_tx_premium_002',
    })
    .returning();
  console.log(`[policy] DL200 SFO-ORD — active (payout $750)`);

  // ── Trigger Event ─────────────────────────────────────────────────────
  const [trigger] = await db
    .insert(triggerEvents)
    .values({
      flightNumber: 'UA100',
      departureDate: '2026-03-20',
      actualDelayMinutes: 47,
      outcome: 'triggered',
      rawDataJson: {
        scheduledDeparture: '2026-03-20T08:00:00Z',
        actualDeparture: '2026-03-20T08:47:00Z',
        source: 'simulation',
        reason: 'ATC ground delay',
      },
      source: 'simulation',
    })
    .returning();
  console.log(`[trigger] UA100 delayed 47 min — triggered`);

  // ── Claim ─────────────────────────────────────────────────────────────
  const [claim] = await db
    .insert(claims)
    .values({
      policyId: policy1!.id,
      triggerEventId: trigger!.id,
      triggerMet: true,
      triggerReason: 'Flight UA100 delayed 47 minutes (threshold: 30 min). Delay falls in 30-60 min tier → 50% payout.',
      payoutAmount: '500.00',
      status: 'approved',
      memoMarkdown: '## Claims Memo\n\nUA100 departed 47 minutes late due to ATC ground delay. Trigger threshold of 30 minutes exceeded. Payout tier: 30-60 min → 50% of requested $1,000 = $500.\n\n**Status: APPROVED**',
    })
    .returning();
  console.log(`[claim] UA100 — approved ($500 payout)`);

  // ── Payout Intent ─────────────────────────────────────────────────────
  const [payout] = await db
    .insert(payoutIntents)
    .values({
      claimId: claim!.id,
      policyId: policy1!.id,
      toAddress: 'rDemoWalletAlice1234567890XRPL',
      amount: '500.00',
      currency: 'RLUSD',
      status: 'confirmed',
      txHash: 'sim_tx_payout_001',
    })
    .returning();
  console.log(`[payout] $500 RLUSD → Alice (confirmed)`);

  // ── Reserve Snapshot ──────────────────────────────────────────────────
  await db.insert(reserveSnapshots).values({
    poolId: pool!.id,
    availableBalance: '10000000.00',
    lockedBalance: '1500000.00',
    reserveSufficiency: '6.6700',
    timestamp: now,
  });
  console.log(`[reserve_snapshot] recorded`);

  // ── Solvency Snapshot ─────────────────────────────────────────────────
  await db.insert(solvencySnapshots).values({
    poolId: pool!.id,
    solvencyBuffer: '5.6700',
    stressLiabilities: '2250000.00',
    availableReserves: '10000000.00',
    timestamp: now,
  });
  console.log(`[solvency_snapshot] recorded`);

  // ── Audit Logs ────────────────────────────────────────────────────────
  const correlationId = `seed_${Date.now()}`;
  const auditEntries = [
    { eventType: 'pool.created', entityType: 'pool', entityId: pool!.id, userId: operatorUser!.id, payloadJson: { name: pool!.name, status: 'active' }, correlationId },
    { eventType: 'deposit.confirmed', entityType: 'capital_deposit', entityId: 'batch', userId: operatorUser!.id, payloadJson: { count: 3, totalAmount: 75000 }, correlationId },
    { eventType: 'quote.generated', entityType: 'policy_quote', entityId: quote1!.id, userId: null, payloadJson: { flightNumber: 'UA100', premium: 88.45 }, correlationId },
    { eventType: 'quote.accepted', entityType: 'policy_quote', entityId: quote1!.id, userId: aliceUser!.id, payloadJson: {}, correlationId },
    { eventType: 'policy.issued', entityType: 'policy', entityId: policy1!.id, userId: null, payloadJson: { flightNumber: 'UA100', payoutAmount: 500 }, correlationId },
    { eventType: 'trigger.ingested', entityType: 'trigger_event', entityId: trigger!.id, userId: null, payloadJson: { flightNumber: 'UA100', delayMinutes: 47 }, correlationId },
    { eventType: 'claim.approved', entityType: 'claim', entityId: claim!.id, userId: null, payloadJson: { payoutAmount: 500, triggerMet: true }, correlationId },
    { eventType: 'payout.confirmed', entityType: 'payout_intent', entityId: payout!.id, userId: null, payloadJson: { amount: 500, txHash: 'sim_tx_payout_001' }, correlationId },
  ];
  await db.insert(auditLogs).values(auditEntries);
  console.log(`[audit] ${auditEntries.length} log entries`);

  // ── Summary ───────────────────────────────────────────────────────────
  console.log('\n========================================');
  console.log('  Seed complete!');
  console.log('========================================');
  console.log(`  Organization:    ${org!.name}`);
  console.log(`  Users:           2 (operator, policyholder)`);
  console.log(`  Pool:            ${pool!.name} (active)`);
  console.log(`  Reserve:         $10M available / $1.5M locked`);
  console.log(`  Capital Deposits: 5 x $2.5M (confirmed)`);
  console.log(`  Policyholder:    ${alice!.name}`);
  console.log(`  Quotes:          2 (1 accepted, 1 pending)`);
  console.log(`  Policies:        2 active (UA100, DL200)`);
  console.log(`  Trigger Events:  1 (UA100 — 47 min delay)`);
  console.log(`  Claims:          1 (approved, $500)`);
  console.log(`  Payout Intents:  1 (confirmed)`);
  console.log(`  Snapshots:       1 reserve, 1 solvency`);
  console.log(`  Audit Logs:      ${auditEntries.length} entries`);
  console.log('========================================\n');

  process.exit(0);
}

seed().catch((err) => {
  console.error('Seed failed:', err);
  process.exit(1);
});

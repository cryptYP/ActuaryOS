/**
 * ActuaryOS Smoke Test
 * End-to-end happy path via HTTP API calls.
 * Usage: pnpm tsx scripts/smoke-test.ts
 */

const API_BASE = process.env.API_URL ?? 'http://localhost:3001/api';
let USER_ID = '';

async function request(method: string, path: string, body?: unknown) {
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(USER_ID ? { 'X-User-Id': USER_ID } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!data.success) {
    throw new Error(`${method} ${path} failed: ${data.error}`);
  }
  return data.data;
}

async function main() {
  console.log('ActuaryOS Smoke Test');
  console.log('====================\n');

  // 1. Health check
  console.log('1. Health check...');
  const health = await request('GET', '/health');
  console.log(`   Status: ${health.status}\n`);

  // Discover a seeded user from the audit log
  console.log('   Discovering seeded user...');
  const auditEntries = await request('GET', '/audit?limit=10');
  const entryWithUser = auditEntries.find((e: { userId: string | null }) => e.userId);
  if (!entryWithUser) throw new Error('No seeded user found in audit log');
  USER_ID = entryWithUser.userId;
  console.log(`   Using user: ${USER_ID}\n`);

  // 2. Create pool
  console.log('2. Creating pool...');
  const pool = await request('POST', '/pools', {
    name: 'Smoke Test Flight Pool',
    description: 'Automated smoke test pool',
    coverageType: 'FLIGHT_DELAY',
    maxCoverage: 50000,
    riskLoadPercent: 20,
    expenseLoadPercent: 10,
    bufferLoadPercent: 5,
  });
  console.log(`   Pool: ${pool.id}\n`);

  // 3. Deposit
  console.log('3. Adding deposit...');
  const deposit = await request('POST', `/pools/${pool.id}/deposits`, {
    amount: 25000,
    depositorId: 'smoke-test-depositor',
  });
  console.log(`   Deposit: ${deposit.id}, Amount: $25,000\n`);

  // 4. Check reserves
  console.log('4. Checking reserves...');
  const reserves = await request('GET', `/pools/${pool.id}/reserves`);
  console.log(`   Available: $${reserves.availableAmount}, Sufficiency: ${reserves.sufficiencyRatio}\n`);

  // 5. Generate quote
  console.log('5. Generating quote...');
  const quote = await request('POST', '/quotes', {
    poolId: pool.id,
    coverageType: 'FLIGHT_DELAY',
    coverageAmount: 500,
    inputData: {
      flightNumber: 'AA100',
      origin: 'JFK',
      destination: 'LAX',
      date: '2026-04-15',
    },
  });
  console.log(`   Quote: ${quote.id}`);
  console.log(`   Premium: $${quote.premium}`);
  console.log(`   Recommendation: ${quote.recommendation}\n`);

  // 6. Issue policy (need a policyholder)
  console.log('6. Issuing policy...');
  const phId = `ph_smoke_${Date.now()}`;
  const policy = await request('POST', '/policies', {
    quoteId: quote.id,
    policyholderId: phId,
    startDate: '2026-04-01T00:00:00Z',
    endDate: '2026-04-30T00:00:00Z',
    policyholderName: 'Smoke Test Traveler',
    policyholderEmail: 'smoke@test.dev',
    walletAddress: 'rSmokeTestWalletAddress',
  });
  console.log(`   Policy: ${policy.id}\n`);

  // 7. Simulate trigger
  console.log('7. Simulating flight delay...');
  const trigger = await request('POST', '/triggers/simulate', {
    poolId: pool.id,
    eventType: 'FLIGHT_DELAY',
    eventData: {
      flightNumber: 'AA100',
      delayMinutes: 90,
      date: '2026-04-15',
    },
  });
  console.log(`   Trigger: ${trigger.id}`);
  console.log(`   Outcome: ${trigger.outcome}`);
  console.log(`   Affected: ${JSON.stringify(trigger.affectedPolicies)}\n`);

  // 8. Evaluate claim
  console.log('8. Evaluating claim...');
  const affectedPolicies = trigger.affectedPolicies as string[];
  if (affectedPolicies.length > 0) {
    const claim = await request('POST', '/claims/evaluate', {
      triggerId: trigger.id,
      policyId: affectedPolicies[0],
    });
    console.log(`   Claim: ${claim.id}`);
    console.log(`   Status: ${claim.status}`);
    console.log(`   Amount: $${claim.approvedAmount}\n`);

    // 9. Create payout
    if (claim.status === 'APPROVED') {
      console.log('9. Creating payout...');
      const payout = await request('POST', '/payouts', {
        claimId: claim.id,
      });
      console.log(`   Payout: ${payout.id}\n`);
    }
  } else {
    console.log('   No affected policies (trigger may not have matched)\n');
    console.log('9. Skipping payout (no affected policies)\n');
  }

  // 10. Dashboard check
  console.log('10. Checking dashboard...');
  const dashboard = await request('GET', `/dashboard/summary?poolId=${pool.id}`);
  console.log(`    Pool: ${dashboard.pool.name}`);
  console.log(`    Active policies: ${dashboard.policies.activeCount}`);
  console.log(`    Claims: ${dashboard.claims.totalCount}`);
  console.log(`    Loss ratio: ${dashboard.claims.lossRatio}\n`);

  // 11. Reserve terminal quote
  console.log('11. Quoting reserve rebalance...');
  const rebalance = await request('POST', '/reserve-terminal/quote', {
    poolId: pool.id,
    fromAsset: 'RLUSD',
    toAsset: 'USDC',
    amount: 1000,
    reason: 'Smoke test rebalance',
  });
  console.log(`    Rebalance: ${rebalance.rebalanceId}`);
  console.log(`    Quote rate: ${rebalance.quote.exchangeRate}\n`);

  // 12. Audit check
  console.log('12. Checking audit log...');
  const auditLogs = await request('GET', '/audit?limit=5');
  console.log(`    Recent entries: ${auditLogs.length}\n`);

  console.log('====================');
  console.log('SMOKE TEST PASSED!');
  console.log('====================');
}

main().catch((err) => {
  console.error('\nSMOKE TEST FAILED:', err.message);
  process.exit(1);
});

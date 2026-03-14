import { PrismaClient } from '@prisma/client';
import { createId } from '@paralleldrive/cuid2';

const prisma = new PrismaClient();

async function main() {
  console.log('Seeding database...');

  // 1. Organization
  const orgId = `org_${createId()}`;
  await prisma.organization.create({
    data: { id: orgId, name: 'ActuaryOS Demo Org' },
  });

  // 2. Users
  const adminId = `usr_${createId()}`;
  const actuaryId = `usr_${createId()}`;
  const viewerId = `usr_${createId()}`;

  await prisma.user.createMany({
    data: [
      { id: adminId, orgId, email: 'admin@actuaryos.dev', name: 'Alice Admin', role: 'admin' },
      { id: actuaryId, orgId, email: 'actuary@actuaryos.dev', name: 'Bob Actuary', role: 'actuary' },
      { id: viewerId, orgId, email: 'viewer@actuaryos.dev', name: 'Charlie Viewer', role: 'viewer' },
    ],
  });

  // 3. Pool - Flight Delay
  const poolId = `pool_${createId()}`;
  const reserveId = `rsv_${createId()}`;

  await prisma.pool.create({
    data: {
      id: poolId,
      orgId,
      name: 'Flight Delay Protection Pool',
      description: 'Parametric flight delay insurance pool backed by RLUSD reserves',
      coverageType: 'FLIGHT_DELAY',
      status: 'ACTIVE',
      maxCoverage: 100000,
      riskLoadPercent: 20,
      expenseLoadPercent: 10,
      bufferLoadPercent: 5,
      reserveAccount: {
        create: {
          id: reserveId,
          totalDeposits: 50000,
          lockedAmount: 1000,
          availableAmount: 49000,
          outstandingLiabilities: 1000,
        },
      },
    },
  });

  // 4. Capital Deposit
  await prisma.capitalDeposit.create({
    data: {
      id: `dep_${createId()}`,
      poolId,
      reserveId,
      amount: 50000,
      depositorId: adminId,
    },
  });

  // 5. Policyholders
  const ph1Id = `ph_${createId()}`;
  const ph2Id = `ph_${createId()}`;

  await prisma.policyholder.createMany({
    data: [
      { id: ph1Id, name: 'David Traveler', email: 'david@example.com', walletAddress: 'rDemoAddress1' },
      { id: ph2Id, name: 'Eve Flyer', email: 'eve@example.com', walletAddress: 'rDemoAddress2' },
    ],
  });

  // 6. Quotes
  const quote1Id = `qt_${createId()}`;
  const quote2Id = `qt_${createId()}`;

  await prisma.policyQuote.createMany({
    data: [
      {
        id: quote1Id,
        poolId,
        policyholderId: ph1Id,
        coverageType: 'FLIGHT_DELAY',
        status: 'APPROVED',
        inputData: { flightNumber: 'AA100', origin: 'JFK', destination: 'LAX', date: '2026-04-15' },
        extractedFeatures: { airline: 'AA', route: 'JFK-LAX', season: 'spring' },
        delayProbability: 0.22,
        concentrationScore: 0.05,
        expectedLoss: 110,
        riskLoad: 22,
        premium: 152,
        coverageAmount: 500,
        recommendation: 'APPROVED',
      },
      {
        id: quote2Id,
        poolId,
        policyholderId: ph2Id,
        coverageType: 'FLIGHT_DELAY',
        status: 'APPROVED',
        inputData: { flightNumber: 'UA456', origin: 'ORD', destination: 'ATL', date: '2026-04-20' },
        extractedFeatures: { airline: 'UA', route: 'ORD-ATL', season: 'spring' },
        delayProbability: 0.28,
        concentrationScore: 0.08,
        expectedLoss: 140,
        riskLoad: 28,
        premium: 198,
        coverageAmount: 500,
        recommendation: 'APPROVED',
      },
    ],
  });

  // 7. Policies
  const pol1Id = `pol_${createId()}`;
  const pol2Id = `pol_${createId()}`;

  await prisma.policy.createMany({
    data: [
      {
        id: pol1Id,
        quoteId: quote1Id,
        poolId,
        policyholderId: ph1Id,
        coverageType: 'FLIGHT_DELAY',
        status: 'ACTIVE',
        premium: 152,
        coverageAmount: 500,
        lockedReserve: 500,
        startDate: new Date('2026-04-01'),
        endDate: new Date('2026-04-30'),
        policyData: { flightNumber: 'AA100', delayThresholdMinutes: 60 },
      },
      {
        id: pol2Id,
        quoteId: quote2Id,
        poolId,
        policyholderId: ph2Id,
        coverageType: 'FLIGHT_DELAY',
        status: 'ACTIVE',
        premium: 198,
        coverageAmount: 500,
        lockedReserve: 500,
        startDate: new Date('2026-04-01'),
        endDate: new Date('2026-04-30'),
        policyData: { flightNumber: 'UA456', delayThresholdMinutes: 60 },
      },
    ],
  });

  // 8. Trigger Event (flight delay for policy 1)
  const triggerId = `trg_${createId()}`;
  await prisma.triggerEvent.create({
    data: {
      id: triggerId,
      poolId,
      eventType: 'FLIGHT_DELAY',
      eventData: { flightNumber: 'AA100', delayMinutes: 90, date: '2026-04-15' },
      outcome: 'TRIGGERED',
      affectedPolicies: [pol1Id],
      source: 'simulated',
    },
  });

  // 9. Claim
  const claimId = `clm_${createId()}`;
  await prisma.claim.create({
    data: {
      id: claimId,
      policyId: pol1Id,
      poolId,
      triggerId,
      status: 'APPROVED',
      claimAmount: 500,
      approvedAmount: 500,
      rationale: 'Flight AA100 delayed by 90 minutes, exceeding 60-minute threshold. Full coverage amount approved per parametric terms.',
    },
  });

  // 10. Reserve Snapshot
  await prisma.reserveSnapshot.create({
    data: {
      id: `rsn_${createId()}`,
      poolId,
      totalDeposits: 50000,
      lockedAmount: 1000,
      availableAmount: 49000,
      outstandingLiabilities: 1000,
      sufficiencyRatio: 49.0,
    },
  });

  // 11. Solvency Snapshot
  await prisma.solvencySnapshot.create({
    data: {
      id: `ssn_${createId()}`,
      poolId,
      availableReserves: 49000,
      stressLiabilities: 15000,
      solvencyBuffer: 30000,
      solvencyRatio: 3.0,
      scenario: 'moderate',
    },
  });

  // 12. Audit Logs
  await prisma.auditLog.createMany({
    data: [
      { id: `aud_${createId()}`, action: 'POOL_CREATED', entityType: 'Pool', entityId: poolId, userId: adminId, metadata: { name: 'Flight Delay Protection Pool' } },
      { id: `aud_${createId()}`, action: 'DEPOSIT_RECEIVED', entityType: 'ReserveAccount', entityId: reserveId, userId: adminId, metadata: { amount: 50000 } },
      { id: `aud_${createId()}`, action: 'POLICY_ISSUED', entityType: 'Policy', entityId: pol1Id, userId: actuaryId, metadata: { premium: 152 } },
      { id: `aud_${createId()}`, action: 'POLICY_ISSUED', entityType: 'Policy', entityId: pol2Id, userId: actuaryId, metadata: { premium: 198 } },
      { id: `aud_${createId()}`, action: 'TRIGGER_SIMULATED', entityType: 'TriggerEvent', entityId: triggerId, userId: actuaryId, metadata: { flightNumber: 'AA100' } },
      { id: `aud_${createId()}`, action: 'CLAIM_APPROVED', entityType: 'Claim', entityId: claimId, userId: actuaryId, metadata: { amount: 500 } },
    ],
  });

  console.log('Seed complete!');
  console.log(`  Org: ${orgId}`);
  console.log(`  Users: ${adminId}, ${actuaryId}, ${viewerId}`);
  console.log(`  Pool: ${poolId}`);
  console.log(`  Policies: ${pol1Id}, ${pol2Id}`);
  console.log(`  Claim: ${claimId}`);
}

main()
  .catch((e) => {
    console.error(e);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });

import { NextResponse } from 'next/server';
import { randomUUID } from 'crypto';
import { apiHandler } from '@/lib/server/api-helpers';
import { getServiceContext } from '@/lib/server/context';
import {
  organizationRepo,
  userRepo,
  poolRepo,
  reserveAccountRepo,
  capitalDepositRepo,
  policyholderRepo,
} from '@actuaryos/data';

export const POST = apiHandler(async () => {
  const { db } = getServiceContext();

  // Check if already seeded
  const existingOrgs = await organizationRepo.list(db);
  if (existingOrgs.length > 0) {
    // Already seeded — just boost existing reserve accounts to insane levels
    const pools = await poolRepo.list(db, {});
    let boosted = 0;
    for (const pool of pools) {
      const account = await reserveAccountRepo.getByPoolId(db, pool.id as string);
      if (account) {
        const currentAvailable = Number(account.availableBalance);
        if (currentAvailable < 5_000_000) {
          await reserveAccountRepo.updateBalances(db, account.id as string, {
            availableBalance: '10000000.00',
            totalDeposited: String(Number(account.totalDeposited) + 10_000_000 - currentAvailable),
          });
          boosted++;
        }
      } else {
        // Pool has no reserve account — create one with massive capital
        await reserveAccountRepo.create(db, {
          id: randomUUID(),
          poolId: pool.id as string,
          availableBalance: '10000000.00',
          lockedBalance: '0.00',
          totalDeposited: '10000000.00',
          totalWithdrawn: '0.00',
        });
        boosted++;
      }
    }

    // Ensure at least one policyholder exists
    const policyholders = await policyholderRepo.list(db);
    if (policyholders.length === 0) {
      const users = await userRepo.list(db, { orgId: existingOrgs[0]!.id as string });
      if (users.length > 0) {
        await policyholderRepo.create(db, {
          id: randomUUID(),
          userId: users[0]!.id as string,
          walletAddress: 'rEQoocrGBhaUjqffit21GpGYLjSCW9QmrX',
          name: 'Default Policyholder',
          email: 'policyholder@actuaryos.dev',
        });
      }
    }

    return NextResponse.json({
      message: `Capital boosted for ${boosted} pools. All reserves set to $10M.`,
      alreadySeeded: true,
      poolsBoosted: boosted,
    });
  }

  // Fresh seed
  const orgId = randomUUID();
  await organizationRepo.create(db, {
    id: orgId,
    name: 'Parametric Insurance Co',
    slug: 'parametric-insurance-co',
  });

  const operatorId = randomUUID();
  await userRepo.create(db, {
    id: operatorId,
    email: 'operator@actuaryos.dev',
    name: 'Operator Admin',
    role: 'operator',
    orgId,
  });

  const aliceId = randomUUID();
  await userRepo.create(db, {
    id: aliceId,
    email: 'alice@example.com',
    name: 'Alice Johnson',
    role: 'policyholder',
    orgId,
  });

  await policyholderRepo.create(db, {
    id: randomUUID(),
    userId: aliceId,
    walletAddress: 'rEQoocrGBhaUjqffit21GpGYLjSCW9QmrX',
    name: 'Alice Johnson',
    email: 'alice@example.com',
  });

  const poolId = randomUUID();
  await poolRepo.create(db, {
    id: poolId,
    orgId,
    name: 'Flight Delay Coverage Pool',
    slug: 'flight-delay-coverage',
    coverageType: 'flight_delay',
    currency: 'RLUSD',
    reserveTargetRatio: '2.0000',
    reserveMinimum: '500000.00',
    maxExposure: '25000000.00',
    payoutRulesJson: {
      minDelayMinutes: 30,
      maxPayoutPerPolicy: 10000,
      payoutTiers: [
        { minDelay: 30, maxDelay: 60, payoutPct: 50 },
        { minDelay: 60, maxDelay: 120, payoutPct: 75 },
        { minDelay: 120, maxDelay: null, payoutPct: 100 },
      ],
    },
    underwritingConfigJson: {
      maxProbabilityThreshold: 0.5,
      minPremiumFloor: 5,
      riskLoadMultiplier: 1.3,
      expenseLoadPct: 0.08,
      bufferLoadPct: 0.05,
    },
    status: 'active',
    createdByUserId: operatorId,
  });

  await reserveAccountRepo.create(db, {
    id: randomUUID(),
    poolId,
    availableBalance: '10000000.00',
    lockedBalance: '1500000.00',
    totalDeposited: '12500000.00',
    totalWithdrawn: '1000000.00',
  });

  for (let i = 1; i <= 5; i++) {
    await capitalDepositRepo.create(db, {
      id: randomUUID(),
      poolId,
      userId: operatorId,
      amount: '2500000.00',
      currency: 'RLUSD',
      txHash: `sim_tx_deposit_00${i}`,
      status: 'confirmed',
    });
  }

  return NextResponse.json({
    message: 'Database seeded with $10M+ capital pool',
    alreadySeeded: false,
    orgId,
    poolId,
    reserves: '$10M available, $1.5M locked',
    deposits: '5 x $2.5M confirmed',
  }, { status: 201 });
});

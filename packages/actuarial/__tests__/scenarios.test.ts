import { describe, it, expect } from 'vitest';
import { runStressTest, runAllStressTests, STRESS_SCENARIOS } from '../src/scenarios/stress.js';

describe('Stress Scenarios', () => {
  const baseInput = {
    availableReserves: 50000,
    outstandingLiabilities: 5000,
    activePolicyCount: 10,
    averageClaimAmount: 500,
    historicalLossRatio: 0.3,
  };

  it('normal scenario has multiplier 1', () => {
    const normal = STRESS_SCENARIOS.find(s => s.type === 'normal')!;
    const result = runStressTest(baseInput, normal);
    expect(result.projectedClaims).toBe(3);
    expect(result.breachesThreshold).toBe(false);
  });

  it('black swan can breach threshold', () => {
    const blackSwan = STRESS_SCENARIOS.find(s => s.type === 'black_swan')!;
    const result = runStressTest(baseInput, blackSwan);
    expect(result.projectedClaims).toBe(60);
    expect(result.projectedPayouts).toBe(90000);
    expect(result.breachesThreshold).toBe(true);
  });

  it('runs all scenarios', () => {
    const results = runAllStressTests(baseInput);
    expect(results).toHaveLength(4);
  });
});

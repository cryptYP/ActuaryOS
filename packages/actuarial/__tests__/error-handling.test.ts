import { describe, it, expect } from 'vitest';
import { computeExpectedLoss } from '../src/pricing/expected-loss.js';
import { computeRiskLoad } from '../src/pricing/risk-load.js';
import { computePremium } from '../src/pricing/premium.js';
import { computeConcentrationScore } from '../src/pricing/concentration.js';
import { computeReserveSufficiency, getSufficiencyLevel, computePostPolicySufficiency } from '../src/reserve/sufficiency.js';
import { computeSolvency, computeSolvencyBuffer, computeSolvencyRatio } from '../src/reserve/solvency.js';
import { runStressTest, STRESS_SCENARIOS, getScenarioByType } from '../src/scenarios/stress.js';
import { computeLossRatio, getLossRatioLevel } from '../src/loss-ratio.js';
import { lookupDelayProbability, getSeasonFromDate } from '../src/scenarios/flight-delay.js';

describe('Expected Loss - Edge Cases', () => {
  it('throws for probability > 1', () => {
    expect(() => computeExpectedLoss(1.1, 500)).toThrow();
  });

  it('throws for probability < 0', () => {
    expect(() => computeExpectedLoss(-0.01, 500)).toThrow();
  });

  it('throws for negative payout amount', () => {
    expect(() => computeExpectedLoss(0.5, -100)).toThrow();
  });

  it('handles probability of exactly 0', () => {
    expect(computeExpectedLoss(0, 1000)).toBe(0);
  });

  it('handles probability of exactly 1', () => {
    expect(computeExpectedLoss(1, 500)).toBe(500);
  });

  it('handles payout amount of 0', () => {
    expect(computeExpectedLoss(0.5, 0)).toBe(0);
  });

  it('handles very small probability', () => {
    expect(computeExpectedLoss(0.001, 10000)).toBeCloseTo(10, 0);
  });

  it('handles very large payout', () => {
    expect(computeExpectedLoss(0.1, 1000000)).toBe(100000);
  });
});

describe('Risk Load - Edge Cases', () => {
  it('throws for percent > 100', () => {
    expect(() => computeRiskLoad(100, 101)).toThrow();
  });

  it('throws for percent < 0', () => {
    expect(() => computeRiskLoad(100, -1)).toThrow();
  });

  it('handles 0 expected loss', () => {
    expect(computeRiskLoad(0, 50)).toBe(0);
  });

  it('handles 100% risk load', () => {
    expect(computeRiskLoad(100, 100)).toBe(100);
  });
});

describe('Premium - Edge Cases', () => {
  it('handles minimum valid inputs', () => {
    const result = computePremium({
      delayProbability: 0,
      expectedPayoutAmount: 1,
      coverageAmount: 1,
      riskLoadPercent: 0,
      expenseLoadPercent: 0,
      bufferLoadPercent: 0,
      concentrationScore: 0,
    });
    expect(result.grossPremium).toBe(0);
  });

  it('handles maximum concentration score', () => {
    const result = computePremium({
      delayProbability: 0.5,
      expectedPayoutAmount: 1000,
      coverageAmount: 1000,
      riskLoadPercent: 20,
      expenseLoadPercent: 10,
      bufferLoadPercent: 5,
      concentrationScore: 0.3,
    });
    expect(result.concentrationLoad).toBeGreaterThan(0);
    expect(result.grossPremium).toBeGreaterThan(result.expectedLoss + result.riskLoad + result.expenseLoad + result.bufferLoad);
  });

  it('premium components sum to gross premium', () => {
    const result = computePremium({
      delayProbability: 0.25,
      expectedPayoutAmount: 800,
      coverageAmount: 800,
      riskLoadPercent: 15,
      expenseLoadPercent: 8,
      bufferLoadPercent: 3,
      concentrationScore: 0.1,
    });
    const sum = result.expectedLoss + result.riskLoad + result.expenseLoad + result.bufferLoad + result.concentrationLoad;
    expect(result.grossPremium).toBeCloseTo(sum, 10);
  });
});

describe('Concentration Score - Edge Cases', () => {
  it('returns 0 when totalPolicies is 0', () => {
    expect(computeConcentrationScore({
      sameRouteCount: 5,
      sameAirlineCount: 5,
      sameDayCount: 5,
      totalPolicies: 0,
    })).toBe(0);
  });

  it('handles single policy pool', () => {
    const score = computeConcentrationScore({
      sameRouteCount: 1,
      sameAirlineCount: 1,
      sameDayCount: 1,
      totalPolicies: 1,
    });
    expect(score).toBeGreaterThan(0);
    expect(score).toBeLessThanOrEqual(0.3);
  });

  it('never exceeds 0.3', () => {
    const score = computeConcentrationScore({
      sameRouteCount: 1000,
      sameAirlineCount: 1000,
      sameDayCount: 1000,
      totalPolicies: 1,
    });
    expect(score).toBeLessThanOrEqual(0.3);
  });
});

describe('Reserve Sufficiency - Edge Cases', () => {
  it('returns Infinity for 0 liabilities', () => {
    expect(computeReserveSufficiency(50000, 0)).toBe(Infinity);
  });

  it('returns Infinity for negative liabilities', () => {
    expect(computeReserveSufficiency(50000, -1)).toBe(Infinity);
  });

  it('handles 0 reserves', () => {
    expect(computeReserveSufficiency(0, 1000)).toBe(0);
  });

  it('classifies Infinity as healthy', () => {
    expect(getSufficiencyLevel(Infinity)).toBe('healthy');
  });

  it('classifies exactly 2.0 as healthy', () => {
    expect(getSufficiencyLevel(2.0)).toBe('healthy');
  });

  it('classifies exactly 1.5 as adequate', () => {
    expect(getSufficiencyLevel(1.5)).toBe('adequate');
  });

  it('classifies exactly 1.0 as warning', () => {
    expect(getSufficiencyLevel(1.0)).toBe('warning');
  });

  it('post-policy sufficiency declines correctly', () => {
    const result = computePostPolicySufficiency(10000, 4000, 6000);
    expect(result.ratio).toBe(1);
    expect(result.level).toBe('warning');
    expect(result.canUnderwrite).toBe(true);
  });

  it('post-policy rejects when reserves insufficient', () => {
    const result = computePostPolicySufficiency(500, 400, 600);
    expect(result.canUnderwrite).toBe(false);
    expect(result.level).toBe('critical');
  });
});

describe('Solvency - Edge Cases', () => {
  it('handles zero stress liabilities', () => {
    const result = computeSolvency(50000, 0);
    expect(result.buffer).toBe(50000);
    expect(result.ratio).toBe(Infinity);
    expect(result.issolvent).toBe(true);
  });

  it('handles zero reserves', () => {
    const result = computeSolvency(0, 10000);
    expect(result.buffer).toBe(-10000);
    expect(result.ratio).toBe(0);
    expect(result.issolvent).toBe(false);
  });

  it('handles equal reserves and liabilities', () => {
    const result = computeSolvency(10000, 10000);
    expect(result.buffer).toBe(0);
    expect(result.ratio).toBe(1);
    expect(result.issolvent).toBe(false); // buffer is 0, not > 0
  });

  it('buffer and ratio are consistent', () => {
    expect(computeSolvencyBuffer(30000, 10000)).toBe(20000);
    expect(computeSolvencyRatio(30000, 10000)).toBe(3);
  });
});

describe('Loss Ratio - Edge Cases', () => {
  it('returns 0 for zero premium', () => {
    expect(computeLossRatio(1000, 0)).toBe(0);
  });

  it('returns 0 for zero claims', () => {
    expect(computeLossRatio(0, 10000)).toBe(0);
  });

  it('returns > 1 when unprofitable', () => {
    const ratio = computeLossRatio(15000, 10000);
    expect(ratio).toBe(1.5);
    expect(getLossRatioLevel(ratio)).toBe('unprofitable');
  });

  it('classifies boundary values correctly', () => {
    expect(getLossRatioLevel(0.59)).toBe('very_profitable');
    expect(getLossRatioLevel(0.6)).toBe('healthy');
    expect(getLossRatioLevel(0.79)).toBe('healthy');
    expect(getLossRatioLevel(0.8)).toBe('marginal');
    expect(getLossRatioLevel(1.0)).toBe('marginal');
    expect(getLossRatioLevel(1.01)).toBe('unprofitable');
  });
});

describe('Stress Scenarios - Edge Cases', () => {
  it('getScenarioByType returns undefined for unknown type', () => {
    expect(getScenarioByType('unknown')).toBeUndefined();
  });

  it('getScenarioByType finds all known types', () => {
    expect(getScenarioByType('normal')).toBeDefined();
    expect(getScenarioByType('moderate')).toBeDefined();
    expect(getScenarioByType('severe')).toBeDefined();
    expect(getScenarioByType('black_swan')).toBeDefined();
  });

  it('handles zero active policies', () => {
    const normal = STRESS_SCENARIOS.find(s => s.type === 'normal')!;
    const result = runStressTest({
      availableReserves: 50000,
      outstandingLiabilities: 0,
      activePolicyCount: 0,
      averageClaimAmount: 500,
      historicalLossRatio: 0.3,
    }, normal);
    expect(result.projectedClaims).toBe(0);
    expect(result.projectedPayouts).toBe(0);
    expect(result.breachesThreshold).toBe(false);
  });

  it('handles zero reserves under stress', () => {
    const severe = STRESS_SCENARIOS.find(s => s.type === 'severe')!;
    const result = runStressTest({
      availableReserves: 0,
      outstandingLiabilities: 5000,
      activePolicyCount: 10,
      averageClaimAmount: 500,
      historicalLossRatio: 0.5,
    }, severe);
    expect(result.reserveAfterStress).toBeLessThan(0);
    expect(result.breachesThreshold).toBe(true);
  });
});

describe('Flight Delay Lookup - Edge Cases', () => {
  it('returns default probability for unknown route', () => {
    const prob = lookupDelayProbability({ route: 'XYZ-ABC' });
    expect(prob).toBe(0.20);
  });

  it('clamps probability to [0, 1]', () => {
    // Even with negative modifiers, should not go below 0
    const prob = lookupDelayProbability({ route: 'LAX-SFO', season: 'fall', airline: 'AS' });
    expect(prob).toBeGreaterThanOrEqual(0);
    expect(prob).toBeLessThanOrEqual(1);
  });

  it('applies both season and airline modifiers', () => {
    const base = lookupDelayProbability({ route: 'JFK-LAX' });
    const winter = lookupDelayProbability({ route: 'JFK-LAX', season: 'winter' });
    const winterAA = lookupDelayProbability({ route: 'JFK-LAX', season: 'winter', airline: 'AA' });
    expect(winter).toBeGreaterThan(base);
    expect(winterAA).toBeGreaterThan(winter);
  });

  it('getSeasonFromDate correctly classifies months', () => {
    expect(getSeasonFromDate('2026-01-15')).toBe('winter');
    expect(getSeasonFromDate('2026-02-15')).toBe('winter');
    expect(getSeasonFromDate('2026-03-15')).toBe('spring');
    expect(getSeasonFromDate('2026-06-15')).toBe('summer');
    expect(getSeasonFromDate('2026-09-15')).toBe('fall');
    expect(getSeasonFromDate('2026-12-15')).toBe('winter');
  });
});

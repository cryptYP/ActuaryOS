import { describe, it, expect } from 'vitest';
import { computeExpectedLoss } from '../src/pricing/expected-loss.js';
import { computeRiskLoad } from '../src/pricing/risk-load.js';
import { computePremium } from '../src/pricing/premium.js';

describe('Expected Loss', () => {
  it('computes expected loss correctly', () => {
    expect(computeExpectedLoss(0.2, 500)).toBe(100);
  });

  it('returns 0 for 0 probability', () => {
    expect(computeExpectedLoss(0, 500)).toBe(0);
  });

  it('throws for invalid probability', () => {
    expect(() => computeExpectedLoss(1.5, 500)).toThrow();
    expect(() => computeExpectedLoss(-0.1, 500)).toThrow();
  });
});

describe('Risk Load', () => {
  it('computes risk load correctly', () => {
    expect(computeRiskLoad(100, 20)).toBe(20);
  });

  it('returns 0 for 0 percent', () => {
    expect(computeRiskLoad(100, 0)).toBe(0);
  });
});

describe('Premium', () => {
  it('computes full premium with all loads', () => {
    const result = computePremium({
      delayProbability: 0.2,
      expectedPayoutAmount: 500,
      coverageAmount: 500,
      riskLoadPercent: 20,
      expenseLoadPercent: 10,
      bufferLoadPercent: 5,
      concentrationScore: 0,
    });

    expect(result.expectedLoss).toBe(100);
    expect(result.riskLoad).toBe(20);
    expect(result.expenseLoad).toBe(10);
    expect(result.bufferLoad).toBe(5);
    expect(result.concentrationLoad).toBe(0);
    expect(result.grossPremium).toBe(135);
  });

  it('adds concentration load', () => {
    const result = computePremium({
      delayProbability: 0.2,
      expectedPayoutAmount: 500,
      coverageAmount: 500,
      riskLoadPercent: 20,
      expenseLoadPercent: 10,
      bufferLoadPercent: 5,
      concentrationScore: 0.1,
    });

    expect(result.concentrationLoad).toBeCloseTo(13.5, 1);
    expect(result.grossPremium).toBeCloseTo(148.5, 1);
  });
});

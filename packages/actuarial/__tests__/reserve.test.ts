import { describe, it, expect } from 'vitest';
import { computeReserveSufficiency, getSufficiencyLevel, computePostPolicySufficiency } from '../src/reserve/sufficiency.js';
import { computeSolvency } from '../src/reserve/solvency.js';

describe('Reserve Sufficiency', () => {
  it('computes sufficiency ratio', () => {
    expect(computeReserveSufficiency(10000, 5000)).toBe(2);
  });

  it('returns Infinity when no liabilities', () => {
    expect(computeReserveSufficiency(10000, 0)).toBe(Infinity);
  });

  it('classifies levels correctly', () => {
    expect(getSufficiencyLevel(3.0)).toBe('healthy');
    expect(getSufficiencyLevel(1.7)).toBe('adequate');
    expect(getSufficiencyLevel(1.2)).toBe('warning');
    expect(getSufficiencyLevel(0.5)).toBe('critical');
  });

  it('computes post-policy sufficiency', () => {
    const result = computePostPolicySufficiency(10000, 4000, 500);
    expect(result.ratio).toBeCloseTo(2.22, 1);
    expect(result.level).toBe('healthy');
    expect(result.canUnderwrite).toBe(true);
  });

  it('rejects when insufficient', () => {
    const result = computePostPolicySufficiency(1000, 900, 500);
    expect(result.ratio).toBeCloseTo(0.71, 1);
    expect(result.canUnderwrite).toBe(false);
  });
});

describe('Solvency', () => {
  it('computes solvency correctly', () => {
    const result = computeSolvency(50000, 15000);
    expect(result.buffer).toBe(35000);
    expect(result.ratio).toBeCloseTo(3.33, 1);
    expect(result.issolvent).toBe(true);
  });

  it('detects insolvency', () => {
    const result = computeSolvency(5000, 10000);
    expect(result.buffer).toBe(-5000);
    expect(result.issolvent).toBe(false);
  });
});

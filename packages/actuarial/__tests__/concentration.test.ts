import { describe, it, expect } from 'vitest';
import { computeConcentrationScore } from '../src/pricing/concentration.js';

describe('Concentration Score', () => {
  it('returns 0 for no policies', () => {
    expect(computeConcentrationScore({
      sameRouteCount: 0,
      sameAirlineCount: 0,
      sameDayCount: 0,
      totalPolicies: 0,
    })).toBe(0);
  });

  it('returns low score for diversified pool', () => {
    const score = computeConcentrationScore({
      sameRouteCount: 1,
      sameAirlineCount: 2,
      sameDayCount: 1,
      totalPolicies: 20,
    });
    expect(score).toBeLessThan(0.05);
  });

  it('returns high score for concentrated pool', () => {
    const score = computeConcentrationScore({
      sameRouteCount: 8,
      sameAirlineCount: 10,
      sameDayCount: 5,
      totalPolicies: 10,
    });
    expect(score).toBeGreaterThan(0.15);
  });

  it('caps at 0.3', () => {
    const score = computeConcentrationScore({
      sameRouteCount: 100,
      sameAirlineCount: 100,
      sameDayCount: 100,
      totalPolicies: 100,
    });
    expect(score).toBeLessThanOrEqual(0.3);
  });
});

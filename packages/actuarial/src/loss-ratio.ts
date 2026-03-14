/**
 * Loss Ratio = Claims Paid / Earned Premium
 *
 * Key metric for pool health:
 * - < 0.6: Very profitable
 * - 0.6 - 0.8: Healthy
 * - 0.8 - 1.0: Marginal
 * - > 1.0: Unprofitable (claims exceed premiums)
 */
export function computeLossRatio(claimsPaid: number, earnedPremium: number): number {
  if (earnedPremium <= 0) return 0;
  return claimsPaid / earnedPremium;
}

export type LossRatioLevel = 'very_profitable' | 'healthy' | 'marginal' | 'unprofitable';

export function getLossRatioLevel(ratio: number): LossRatioLevel {
  if (ratio < 0.6) return 'very_profitable';
  if (ratio < 0.8) return 'healthy';
  if (ratio <= 1.0) return 'marginal';
  return 'unprofitable';
}

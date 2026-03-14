/**
 * Reserve Sufficiency = Available Reserves / Outstanding Liabilities
 *
 * Thresholds:
 * - >= 2.0: Healthy
 * - >= 1.5: Adequate
 * - >= 1.0: Warning
 * - < 1.0: Critical (insufficient reserves)
 */
export function computeReserveSufficiency(
  availableReserves: number,
  outstandingLiabilities: number,
): number {
  if (outstandingLiabilities <= 0) return Infinity;
  return availableReserves / outstandingLiabilities;
}

export type SufficiencyLevel = 'healthy' | 'adequate' | 'warning' | 'critical';

export function getSufficiencyLevel(ratio: number): SufficiencyLevel {
  if (ratio >= 2.0) return 'healthy';
  if (ratio >= 1.5) return 'adequate';
  if (ratio >= 1.0) return 'warning';
  return 'critical';
}

/**
 * Determine if a new policy can be underwritten based on reserve impact.
 * Returns the sufficiency ratio after the policy would be issued.
 */
export function computePostPolicySufficiency(
  availableReserves: number,
  currentLiabilities: number,
  newCoverageAmount: number,
): { ratio: number; level: SufficiencyLevel; canUnderwrite: boolean } {
  const newLiabilities = currentLiabilities + newCoverageAmount;
  const ratio = computeReserveSufficiency(availableReserves, newLiabilities);
  const level = getSufficiencyLevel(ratio);
  return {
    ratio,
    level,
    canUnderwrite: ratio >= 1.0,
  };
}

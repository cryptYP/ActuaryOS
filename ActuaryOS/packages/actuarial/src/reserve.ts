// ---------------------------------------------------------------------------
// Reserve Sufficiency & Loss Ratio
// ---------------------------------------------------------------------------

import type { ReserveImpact } from "@actuaryos/types";

/**
 * Loss Ratio = Claims Paid / Earned Premium.
 * Returns Infinity when earnedPremium is 0 (no premium collected yet).
 */
export function calculateLossRatio(
  claimsPaid: number,
  earnedPremium: number,
): number {
  if (earnedPremium === 0) return claimsPaid === 0 ? 0 : Infinity;
  return claimsPaid / earnedPremium;
}

/**
 * Reserve Sufficiency = Available Reserves / Expected Outstanding Liabilities.
 * > 1.5 is healthy, 1.0-1.5 is warning, < 1.0 is critical.
 * Returns Infinity when liabilities are 0 (fully capitalised, no exposure).
 */
export function calculateReserveSufficiency(
  availableReserves: number,
  expectedOutstandingLiabilities: number,
): number {
  if (expectedOutstandingLiabilities === 0) return Infinity;
  return availableReserves / expectedOutstandingLiabilities;
}

/**
 * Assess how issuing a new policy would impact reserve metrics.
 *
 * - Locks the newPolicyExpectedLoss from available into locked reserves.
 * - Adds newPolicyExpectedLoss to outstanding liabilities.
 * - Computes before/after sufficiency and solvency buffers.
 */
export function assessReserveImpact(params: {
  currentAvailableReserves: number;
  currentLockedReserves: number;
  newPolicyExpectedLoss: number;
  newPolicyPayout: number;
  existingExpectedLiabilities: number;
}): ReserveImpact {
  const {
    currentAvailableReserves,
    currentLockedReserves,
    newPolicyExpectedLoss,
    newPolicyPayout,
    existingExpectedLiabilities,
  } = params;

  // New outstanding liabilities includes the full payout exposure
  const newExpectedOutstandingLiabilities =
    existingExpectedLiabilities + newPolicyPayout;

  // Before issuing
  const reserveSufficiencyBefore = calculateReserveSufficiency(
    currentAvailableReserves,
    existingExpectedLiabilities,
  );

  // After issuing: move expectedLoss from available to locked
  const availableAfter = currentAvailableReserves - newPolicyExpectedLoss;
  const reserveSufficiencyAfter = calculateReserveSufficiency(
    availableAfter,
    newExpectedOutstandingLiabilities,
  );

  // Solvency buffer = (available + locked) - liabilities
  const totalReservesBefore = currentAvailableReserves + currentLockedReserves;
  const solvencyBufferBefore =
    totalReservesBefore - existingExpectedLiabilities;

  const totalReservesAfter =
    availableAfter + currentLockedReserves + newPolicyExpectedLoss;
  const solvencyBufferAfter =
    totalReservesAfter - newExpectedOutstandingLiabilities;

  return {
    newExpectedOutstandingLiabilities,
    reserveSufficiencyBefore,
    reserveSufficiencyAfter,
    solvencyBufferBefore,
    solvencyBufferAfter,
  };
}

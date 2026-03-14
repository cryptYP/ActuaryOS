/**
 * Concentration risk penalty (0.0 - 0.3).
 * Penalizes over-concentration on a single route, airline, or day.
 * This is added as an additional load on the premium.
 */

export interface ConcentrationInput {
  /** Number of policies on the same route in this pool */
  sameRouteCount: number;
  /** Number of policies on the same airline in this pool */
  sameAirlineCount: number;
  /** Number of policies on the same departure day in this pool */
  sameDayCount: number;
  /** Total active policies in the pool */
  totalPolicies: number;
}

/**
 * Returns a concentration score from 0.0 (diversified) to 0.3 (highly concentrated).
 * Score is weighted: route (50%), airline (30%), day (20%).
 */
export function computeConcentrationScore(input: ConcentrationInput): number {
  if (input.totalPolicies === 0) return 0;

  const routeRatio = Math.min(input.sameRouteCount / Math.max(input.totalPolicies, 1), 1);
  const airlineRatio = Math.min(input.sameAirlineCount / Math.max(input.totalPolicies, 1), 1);
  const dayRatio = Math.min(input.sameDayCount / Math.max(input.totalPolicies, 1), 1);

  const weightedScore = routeRatio * 0.5 + airlineRatio * 0.3 + dayRatio * 0.2;
  return Math.min(weightedScore * 0.3, 0.3);
}

/**
 * Compute concentration load as additional premium charge.
 * ConcentrationLoad = basePremium x concentrationScore
 */
export function computeConcentrationLoad(basePremium: number, concentrationScore: number): number {
  return basePremium * concentrationScore;
}

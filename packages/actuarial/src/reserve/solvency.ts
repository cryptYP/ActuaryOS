/**
 * Solvency Buffer = Available Reserves - Stress Liabilities
 * Solvency Ratio = Available Reserves / Stress Liabilities
 *
 * Stress liabilities are calculated by applying a stress multiplier
 * to the outstanding liabilities based on the scenario type.
 */
export function computeSolvencyBuffer(
  availableReserves: number,
  stressLiabilities: number,
): number {
  return availableReserves - stressLiabilities;
}

export function computeSolvencyRatio(
  availableReserves: number,
  stressLiabilities: number,
): number {
  if (stressLiabilities <= 0) return Infinity;
  return availableReserves / stressLiabilities;
}

export interface SolvencyResult {
  buffer: number;
  ratio: number;
  issolvent: boolean;
}

export function computeSolvency(
  availableReserves: number,
  stressLiabilities: number,
): SolvencyResult {
  const buffer = computeSolvencyBuffer(availableReserves, stressLiabilities);
  const ratio = computeSolvencyRatio(availableReserves, stressLiabilities);
  return {
    buffer,
    ratio,
    issolvent: buffer > 0,
  };
}

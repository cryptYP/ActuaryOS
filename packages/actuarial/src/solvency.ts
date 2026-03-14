// ---------------------------------------------------------------------------
// Solvency Buffer & Scenario Stress Analysis
// ---------------------------------------------------------------------------

import type { ScenarioSeverity } from "@actuaryos/types";

export const STRESS_MULTIPLIERS = {
  normal: 1.0,
  moderate: 1.5,
  severe: 2.5,
  black_swan: 4.0,
} as const;

export interface ScenarioResult {
  severity: ScenarioSeverity;
  stressMultiplier: number;
  stressedLoss: number;
  totalStressedLiabilities: number;
  solvencyBuffer: number;
  isSolvent: boolean;
}

export interface ScenarioAnalysisResult {
  scenarios: ScenarioResult[];
  worstCaseSolvencyBuffer: number;
  isSolventUnderAllScenarios: boolean;
}

/**
 * Solvency Buffer = Available Reserves - Stress-Scenario Liabilities.
 * Positive = solvent, zero or negative = insolvent under the scenario.
 */
export function calculateSolvencyBuffer(
  availableReserves: number,
  stressScenarioLiabilities: number,
): number {
  return availableReserves - stressScenarioLiabilities;
}

/**
 * Apply a stress multiplier to the base expected loss.
 */
export function calculateScenarioStress(
  baseExpectedLoss: number,
  severity: ScenarioSeverity,
): number {
  const multiplier = STRESS_MULTIPLIERS[severity];
  return baseExpectedLoss * multiplier;
}

/**
 * Run all 4 scenario severities and return full analysis.
 */
export function runScenarioAnalysis(params: {
  baseExpectedLoss: number;
  availableReserves: number;
  existingLiabilities: number;
}): ScenarioAnalysisResult {
  const { baseExpectedLoss, availableReserves, existingLiabilities } = params;

  const severities: ScenarioSeverity[] = [
    "normal",
    "moderate",
    "severe",
    "black_swan",
  ];

  const scenarios: ScenarioResult[] = severities.map((severity) => {
    const stressMultiplier = STRESS_MULTIPLIERS[severity];
    const stressedLoss = calculateScenarioStress(baseExpectedLoss, severity);
    const totalStressedLiabilities = existingLiabilities + stressedLoss;
    const solvencyBuffer = calculateSolvencyBuffer(
      availableReserves,
      totalStressedLiabilities,
    );

    return {
      severity,
      stressMultiplier,
      stressedLoss,
      totalStressedLiabilities,
      solvencyBuffer,
      isSolvent: solvencyBuffer >= 0,
    };
  });

  const worstCaseSolvencyBuffer = Math.min(
    ...scenarios.map((s) => s.solvencyBuffer),
  );
  const isSolventUnderAllScenarios = scenarios.every((s) => s.isSolvent);

  return {
    scenarios,
    worstCaseSolvencyBuffer,
    isSolventUnderAllScenarios,
  };
}

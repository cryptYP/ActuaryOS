import type { StressScenario, StressTestInput, StressTestOutput } from '@actuaryos/types';

/**
 * Predefined stress scenarios with multipliers.
 */
export const STRESS_SCENARIOS: StressScenario[] = [
  {
    type: 'normal',
    name: 'Normal Operations',
    description: 'Expected claim frequency and severity under normal conditions',
    claimsMultiplier: 1.0,
    severityMultiplier: 1.0,
  },
  {
    type: 'moderate',
    name: 'Moderate Stress',
    description: 'Elevated claims due to seasonal disruptions or regional events',
    claimsMultiplier: 2.0,
    severityMultiplier: 1.5,
  },
  {
    type: 'severe',
    name: 'Severe Stress',
    description: 'Major disruption causing widespread claims (e.g., severe weather system)',
    claimsMultiplier: 5.0,
    severityMultiplier: 2.0,
  },
  {
    type: 'black_swan',
    name: 'Black Swan Event',
    description: 'Catastrophic event with correlated claims across all policies (e.g., volcanic ash cloud)',
    claimsMultiplier: 20.0,
    severityMultiplier: 3.0,
  },
];

/**
 * Run a stress test for a given scenario.
 */
export function runStressTest(
  input: StressTestInput,
  scenario: StressScenario,
): StressTestOutput {
  const projectedClaims = input.activePolicyCount * scenario.claimsMultiplier * input.historicalLossRatio;
  const projectedPayouts = projectedClaims * input.averageClaimAmount * scenario.severityMultiplier;
  const reserveAfterStress = input.availableReserves - projectedPayouts;
  const solvencyRatio = projectedPayouts > 0
    ? input.availableReserves / projectedPayouts
    : Infinity;

  return {
    scenario,
    projectedClaims,
    projectedPayouts,
    reserveAfterStress,
    solvencyRatio,
    breachesThreshold: reserveAfterStress < 0,
  };
}

/**
 * Run all stress scenarios and return results.
 */
export function runAllStressTests(input: StressTestInput): StressTestOutput[] {
  return STRESS_SCENARIOS.map((scenario) => runStressTest(input, scenario));
}

export function getScenarioByType(type: string): StressScenario | undefined {
  return STRESS_SCENARIOS.find((s) => s.type === type);
}

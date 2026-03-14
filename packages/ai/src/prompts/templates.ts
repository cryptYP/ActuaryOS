export const PROMPTS = {
  underwritingMemo: (data: {
    coverageType: string;
    inputData: Record<string, unknown>;
    features: Record<string, unknown>;
    probability: number;
    premium: number;
    expectedLoss: number;
    concentrationScore: number;
    reserveImpact: { currentSufficiency: number; postPolicySufficiency: number };
  }) => `You are an expert actuarial underwriter analyzing a policy quote for a ${data.coverageType} insurance pool.

## Input Data
${JSON.stringify(data.inputData, null, 2)}

## Extracted Features
${JSON.stringify(data.features, null, 2)}

## Pricing Analysis
- Delay Probability: ${(data.probability * 100).toFixed(1)}%
- Expected Loss: $${data.expectedLoss.toFixed(2)}
- Computed Premium: $${data.premium.toFixed(2)}
- Concentration Score: ${(data.concentrationScore * 100).toFixed(1)}%

## Reserve Impact
- Current Sufficiency Ratio: ${data.reserveImpact.currentSufficiency.toFixed(2)}x
- Post-Policy Sufficiency: ${data.reserveImpact.postPolicySufficiency.toFixed(2)}x

Write a concise underwriting analysis memo with:
1. Risk assessment
2. Premium adequacy evaluation
3. Recommendation (APPROVE, REVIEW, or DECLINE)
4. Key factors and conditions
Format as markdown.`,

  reserveMemo: (data: {
    poolName: string;
    reserves: { totalDeposits: number; locked: number; available: number; liabilities: number };
    sufficiencyRatio: number;
    activePolicies: number;
    totalPremiums: number;
    stressResults: Array<{ scenario: string; reserveAfter: number; breaches: boolean }>;
  }) => `You are a reserve risk analyst reviewing the reserve position of the "${data.poolName}" insurance pool.

## Reserve Position
- Total Deposits: $${data.reserves.totalDeposits.toLocaleString()}
- Locked: $${data.reserves.locked.toLocaleString()}
- Available: $${data.reserves.available.toLocaleString()}
- Outstanding Liabilities: $${data.reserves.liabilities.toLocaleString()}
- Sufficiency Ratio: ${data.sufficiencyRatio.toFixed(2)}x

## Portfolio
- Active Policies: ${data.activePolicies}
- Total Premiums Collected: $${data.totalPremiums.toLocaleString()}

## Stress Test Results
${data.stressResults.map((r) => `- ${r.scenario}: Reserve after stress = $${r.reserveAfter.toLocaleString()} ${r.breaches ? '(BREACH)' : '(OK)'}`).join('\n')}

Write a reserve analysis memo with:
1. Current state assessment
2. Risk factors
3. Stress test interpretation
4. Recommendations
Format as markdown.`,

  claimsRationale: (data: {
    triggerEvent: Record<string, unknown>;
    policy: { coverageType: string; coverageAmount: number; policyData: Record<string, unknown> };
    claimAmount: number;
  }) => `You are a claims adjudicator analyzing a parametric insurance claim.

## Trigger Event
${JSON.stringify(data.triggerEvent, null, 2)}

## Policy Details
- Coverage Type: ${data.policy.coverageType}
- Coverage Amount: $${data.policy.coverageAmount}
- Policy Terms: ${JSON.stringify(data.policy.policyData, null, 2)}

## Claim
- Claim Amount: $${data.claimAmount}

Analyze this claim and provide:
1. Trigger validation (does the event meet policy terms?)
2. Coverage validation (is the claim within policy limits?)
3. Decision: APPROVE or DENY
4. Detailed rationale
Format as markdown.`,

  scenarioNarrative: (data: {
    scenarioType: string;
    multiplier: number;
    projectedClaims: number;
    projectedPayouts: number;
    reserveAfterStress: number;
  }) => `You are a risk analyst writing a narrative for a "${data.scenarioType}" stress scenario.

## Scenario Parameters
- Claims Multiplier: ${data.multiplier}x
- Projected Claims: ${data.projectedClaims}
- Projected Payouts: $${data.projectedPayouts.toLocaleString()}
- Reserve After Stress: $${data.reserveAfterStress.toLocaleString()}

Write a brief narrative (2-3 paragraphs) explaining:
1. What kind of real-world events would trigger this scenario
2. The expected impact on the pool
3. Whether the reserve position is adequate
Format as markdown.`,

  extraction: (inputData: Record<string, unknown>) =>
    `Extract structured flight booking data from the following input. Return a JSON object with these exact fields:
- airline (2-letter IATA code)
- flightNumber (e.g., "AA100")
- origin (3-letter IATA code)
- destination (3-letter IATA code)
- departureDate (YYYY-MM-DD)
- season ("winter", "spring", "summer", or "fall")
- route (origin-destination, e.g., "JFK-LAX")

Input:
${JSON.stringify(inputData, null, 2)}`,
};

// ---------------------------------------------------------------------------
// Prompt templates — template literal functions for AI memo generation
// ---------------------------------------------------------------------------

export function underwritingMemoPrompt(data: {
  flightNumber: string;
  airline: string;
  route: string;
  departureDate: string;
  probability: number;
  expectedLoss: number;
  premium: number;
  reserveSufficiencyBefore: number;
  reserveSufficiencyAfter: number;
  solvencyBufferBefore: number;
  solvencyBufferAfter: number;
  concentrationScore: number;
  drivers: string[];
  warnings: string[];
  recommendation: string;
  confidenceBand: string;
}): string {
  const driversBlock = data.drivers.map((d) => `  - ${d}`).join("\n");
  const warningsBlock =
    data.warnings.length > 0
      ? data.warnings.map((w) => `  - ${w}`).join("\n")
      : "  - None";

  return `You are a senior actuarial analyst producing a formal underwriting memo for parametric flight delay insurance.

Given the following risk assessment data, produce a structured underwriting memo in markdown format.

## Input Data
- **Flight**: ${data.flightNumber} (${data.airline})
- **Route**: ${data.route}
- **Departure Date**: ${data.departureDate}
- **Trigger Probability**: ${(data.probability * 100).toFixed(2)}%
- **Expected Loss**: $${data.expectedLoss.toFixed(2)}
- **Quoted Premium**: $${data.premium.toFixed(2)}
- **Reserve Sufficiency**: ${(data.reserveSufficiencyBefore * 100).toFixed(1)}% → ${(data.reserveSufficiencyAfter * 100).toFixed(1)}%
- **Solvency Buffer**: ${(data.solvencyBufferBefore * 100).toFixed(1)}% → ${(data.solvencyBufferAfter * 100).toFixed(1)}%
- **Concentration Score**: ${(data.concentrationScore * 100).toFixed(1)}%
- **Key Risk Drivers**:
${driversBlock}
- **Warnings**:
${warningsBlock}
- **Model Recommendation**: ${data.recommendation}
- **Confidence Band**: ${data.confidenceBand}

## Required Memo Sections
1. **Summary** — 2-3 sentence executive summary of the risk and recommendation.
2. **Key Risk Drivers** — Explain each driver's impact on the risk profile.
3. **Premium Adequacy Analysis** — Is the premium sufficient relative to expected loss? What is the loss ratio?
4. **Reserve Impact Assessment** — How does binding this policy affect reserve sufficiency and solvency?
5. **Concentration Risk** — Assess portfolio concentration from this exposure (airline, route, date).
6. **Scenario Sensitivity** — How would this policy perform under moderate and severe stress scenarios?
7. **Recommendation with Rationale** — Final recommendation (approve/review/decline) with clear reasoning.
8. **Caveats** — Data limitations, model assumptions, confidence band implications.

Write the memo in professional actuarial language. Be concise but thorough.`;
}

export function reserveMemoPrompt(data: {
  poolName: string;
  availableReserves: number;
  lockedReserves: number;
  reserveSufficiency: number;
  solvencyBuffer: number;
  lossRatio: number;
  activePolicies: number;
  totalLiabilities: number;
  scenarioResults: Array<{
    severity: string;
    stressedLiabilities: number;
    buffer: number;
  }>;
}): string {
  const scenarioLines = data.scenarioResults
    .map(
      (s) =>
        `  - **${s.severity}**: Stressed liabilities $${s.stressedLiabilities.toFixed(2)}, Buffer ${(s.buffer * 100).toFixed(1)}%`
    )
    .join("\n");

  return `You are a senior actuarial analyst producing a reserve health analysis memo for a parametric insurance pool.

Given the following reserve data, produce a structured reserve health memo in markdown format.

## Pool Data
- **Pool Name**: ${data.poolName}
- **Available Reserves**: $${data.availableReserves.toFixed(2)}
- **Locked Reserves**: $${data.lockedReserves.toFixed(2)}
- **Reserve Sufficiency Ratio**: ${(data.reserveSufficiency * 100).toFixed(1)}%
- **Solvency Buffer**: ${(data.solvencyBuffer * 100).toFixed(1)}%
- **Loss Ratio**: ${(data.lossRatio * 100).toFixed(1)}%
- **Active Policies**: ${data.activePolicies}
- **Total Outstanding Liabilities**: $${data.totalLiabilities.toFixed(2)}

## Scenario Stress Results
${scenarioLines}

## Required Memo Sections
1. **Summary** — Executive overview of reserve health.
2. **Reserve Adequacy** — Is the reserve sufficient to cover expected and stressed liabilities?
3. **Solvency Analysis** — Current solvency buffer and trajectory.
4. **Loss Ratio Commentary** — Is the loss ratio within acceptable bounds?
5. **Stress Test Results** — Analysis of each scenario's impact.
6. **Recommendations** — Actions to improve reserve posture if needed.
7. **Risk Flags** — Any immediate concerns or threshold breaches.

Write the memo in professional actuarial language. Be concise but thorough.`;
}

export function claimsMemoPrompt(data: {
  policyId: string;
  flightNumber: string;
  triggerThreshold: number;
  actualDelay: number;
  triggerMet: boolean;
  payoutAmount: number;
  policyPremium: number;
  poolLossRatio: number;
}): string {
  return `You are a senior claims analyst producing a claims decision explanation for a parametric flight delay insurance claim.

Given the following claims data, produce a structured claims decision memo in markdown format.

## Claim Data
- **Policy ID**: ${data.policyId}
- **Flight**: ${data.flightNumber}
- **Trigger Threshold**: ${data.triggerThreshold} minutes
- **Actual Delay**: ${data.actualDelay} minutes
- **Trigger Met**: ${data.triggerMet ? "Yes" : "No"}
- **Payout Amount**: $${data.payoutAmount.toFixed(2)}
- **Premium Paid**: $${data.policyPremium.toFixed(2)}
- **Pool Loss Ratio (post-claim)**: ${(data.poolLossRatio * 100).toFixed(1)}%

## Required Memo Sections
1. **Summary** — Brief overview of the claim and outcome.
2. **Trigger Evaluation** — How the parametric trigger was evaluated against the threshold.
3. **Payout Determination** — How the payout amount was calculated.
4. **Financial Impact** — Impact on the pool's loss ratio and reserves.
5. **Decision** — Final claim decision with rationale.

Write the memo in clear, professional language suitable for audit trail documentation.`;
}

export function featureExtractionPrompt(rawInput: string): string {
  return `You are a data extraction engine for a parametric insurance platform.

Extract structured underwriting features from the following raw input text. Return a JSON object with the following fields:

- flightNumber (string): The flight number (e.g., "AA123")
- airline (string): The airline name
- origin (string): Origin airport code (e.g., "JFK")
- destination (string): Destination airport code (e.g., "LAX")
- departureDate (string): Departure date in YYYY-MM-DD format
- triggerThresholdMinutes (number): Delay threshold in minutes that triggers payout
- requestedPayout (number): Requested payout amount in USD
- coverageType (string): One of "flight_delay", "weather", "shipping", "event_cancellation", "custom"

If a field cannot be determined from the input, use null.

## Raw Input
${rawInput}

Return ONLY the JSON object, no additional text.`;
}

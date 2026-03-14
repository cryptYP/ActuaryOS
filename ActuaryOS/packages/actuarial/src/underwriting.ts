// ---------------------------------------------------------------------------
// Underwriting Result Assembler
// Combines flight risk, pricing, reserves, and concentration into a decision.
// ---------------------------------------------------------------------------

import type {
  CoverageType,
  UnderwritingRecommendation,
  UnderwritingResult,
  ReserveImpact,
} from "@actuaryos/types";
import type { PremiumResult } from "./pricing";
import type { FlightRiskAssessment } from "./flight-risk";
import type { ConcentrationResult } from "./concentration";

export interface UnderwritingInput {
  flightRisk: FlightRiskAssessment;
  premiumResult: PremiumResult;
  reserveImpact: ReserveImpact;
  concentrationResult: ConcentrationResult;
  requestedPayout: number;
  coverageType: CoverageType;
}

/**
 * Decision logic:
 *  - APPROVE if probability < 0.5 AND concentration < 0.8 AND premium reasonable
 *  - REVIEW if reserveSufficiencyAfter < 1.0 OR high probability/concentration
 *  - DECLINE only for extreme cases (premium > payout or probability > 0.8)
 */
function determineRecommendation(
  input: UnderwritingInput,
): UnderwritingRecommendation {
  const { flightRisk, premiumResult, concentrationResult, requestedPayout, reserveImpact } = input;

  // Only hard-decline truly extreme cases
  if (premiumResult.premium > requestedPayout * 0.9) return "decline";
  if (flightRisk.probabilityOfDelay > 0.8) return "decline";

  // Approve: reasonable risk profile
  if (
    flightRisk.probabilityOfDelay < 0.5 &&
    concentrationResult.score < 0.8 &&
    premiumResult.premium <= requestedPayout * 0.5
  ) {
    return "approve";
  }

  // Everything else: review (operator can override)
  return "review";
}

/**
 * Build a human-readable underwriting memo summarising the decision drivers.
 */
function buildMemo(
  input: UnderwritingInput,
  recommendation: UnderwritingRecommendation,
): string {
  const { flightRisk, premiumResult, reserveImpact, concentrationResult } = input;

  const lines: string[] = [
    `## Underwriting Memo`,
    ``,
    `**Recommendation:** ${recommendation.toUpperCase()}`,
    ``,
    `### Risk Assessment`,
    `- Probability of delay: ${(flightRisk.probabilityOfDelay * 100).toFixed(1)}%`,
    `- Confidence: ${flightRisk.confidenceBand}`,
    `- Concentration score: ${(concentrationResult.score * 100).toFixed(1)}%`,
    ``,
    `### Premium Build-up`,
    `- Expected loss: ${premiumResult.expectedLoss.toFixed(2)}`,
    `- Risk load: ${premiumResult.riskLoad.toFixed(2)}`,
    `- Expense load: ${premiumResult.expenseLoad.toFixed(2)}`,
    `- Buffer load: ${premiumResult.bufferLoad.toFixed(2)}`,
    `- **Total premium: ${premiumResult.premium.toFixed(2)}**`,
    ``,
    `### Reserve Impact`,
    `- Sufficiency before: ${reserveImpact.reserveSufficiencyBefore.toFixed(2)}`,
    `- Sufficiency after: ${reserveImpact.reserveSufficiencyAfter.toFixed(2)}`,
    `- Solvency buffer after: ${reserveImpact.solvencyBufferAfter.toFixed(2)}`,
  ];

  if (flightRisk.drivers.length > 0) {
    lines.push(``, `### Risk Drivers`);
    for (const d of flightRisk.drivers) {
      lines.push(`- ${d}`);
    }
  }

  if (concentrationResult.warnings.length > 0) {
    lines.push(``, `### Concentration Warnings`);
    for (const w of concentrationResult.warnings) {
      lines.push(`- ${w}`);
    }
  }

  return lines.join("\n");
}

/**
 * Assemble the full underwriting result from all sub-module outputs.
 */
export function assembleUnderwritingResult(
  input: UnderwritingInput,
  quoteId: string,
): UnderwritingResult {
  const recommendation = determineRecommendation(input);
  const memoMarkdown = buildMemo(input, recommendation);

  // Merge warnings from concentration + any driver-based warnings
  const warnings: string[] = [...input.concentrationResult.warnings];
  if (input.reserveImpact.reserveSufficiencyAfter < 1.5) {
    warnings.push(
      `Reserve sufficiency after issuance (${input.reserveImpact.reserveSufficiencyAfter.toFixed(2)}) is below 1.5 target`,
    );
  }
  if (input.flightRisk.probabilityOfDelay > 0.5) {
    warnings.push(
      `High delay probability: ${(input.flightRisk.probabilityOfDelay * 100).toFixed(1)}%`,
    );
  }

  return {
    quoteId,
    coverageType: input.coverageType,
    probabilityOfTrigger: input.flightRisk.probabilityOfDelay,
    expectedPayout: input.requestedPayout,
    expectedLoss: input.premiumResult.expectedLoss,
    riskLoad: input.premiumResult.riskLoad,
    expenseLoad: input.premiumResult.expenseLoad,
    bufferLoad: input.premiumResult.bufferLoad,
    premium: input.premiumResult.premium,
    reserveImpact: input.reserveImpact,
    recommendation,
    confidenceBand: input.flightRisk.confidenceBand,
    drivers: input.flightRisk.drivers,
    warnings,
    memoMarkdown,
  };
}

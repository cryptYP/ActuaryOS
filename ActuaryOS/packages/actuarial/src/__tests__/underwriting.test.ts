import { describe, it, expect } from "vitest";
import { assembleUnderwritingResult } from "../underwriting";
import type { UnderwritingInput } from "../underwriting";
import type { ReserveImpact } from "@actuaryos/types";
import type { PremiumResult } from "../pricing";
import type { FlightRiskAssessment } from "../flight-risk";
import type { ConcentrationResult } from "../concentration";

function makeInput(overrides: Partial<{
  probabilityOfDelay: number;
  premium: number;
  requestedPayout: number;
  reserveSufficiencyAfter: number;
  concentrationScore: number;
}>): UnderwritingInput {
  const {
    probabilityOfDelay = 0.15,
    premium = 100,
    requestedPayout = 1000,
    reserveSufficiencyAfter = 2.5,
    concentrationScore = 0.2,
  } = overrides;

  const flightRisk: FlightRiskAssessment = {
    probabilityOfDelay,
    seasonalFactor: 1.0,
    weatherFactor: 1.0,
    airlineFactor: 1.0,
    adjustedRate: probabilityOfDelay,
    confidenceBand: "high",
    drivers: [],
  };

  const premiumResult: PremiumResult = {
    expectedLoss: 50,
    riskLoad: 12.5,
    expenseLoad: 5,
    bufferLoad: 0,
    premium,
  };

  const reserveImpact: ReserveImpact = {
    newExpectedOutstandingLiabilities: 5000,
    reserveSufficiencyBefore: 3.0,
    reserveSufficiencyAfter,
    solvencyBufferBefore: 10000,
    solvencyBufferAfter: 8000,
  };

  const concentrationResult: ConcentrationResult = {
    score: concentrationScore,
    routeConcentration: 0.1,
    airlineConcentration: 0.1,
    dateConcentration: 0,
    warnings: [],
  };

  return {
    flightRisk,
    premiumResult,
    reserveImpact,
    concentrationResult,
    requestedPayout,
    coverageType: "flight_delay",
  };
}

describe("assembleUnderwritingResult", () => {
  it("approves healthy scenario", () => {
    const input = makeInput({
      probabilityOfDelay: 0.15,
      premium: 100,
      requestedPayout: 1000,
      reserveSufficiencyAfter: 2.5,
      concentrationScore: 0.2,
    });

    const result = assembleUnderwritingResult(input, "quote-001");

    expect(result.recommendation).toBe("approve");
    expect(result.quoteId).toBe("quote-001");
    expect(result.coverageType).toBe("flight_delay");
  });

  it("declines when reserves are insufficient (sufficiency < 1.0)", () => {
    const input = makeInput({
      reserveSufficiencyAfter: 0.8,
    });

    const result = assembleUnderwritingResult(input, "quote-002");
    expect(result.recommendation).toBe("decline");
  });

  it("declines when premium exceeds 50% of requested payout", () => {
    const input = makeInput({
      premium: 600,
      requestedPayout: 1000, // 600 > 500 (50% of 1000)
    });

    const result = assembleUnderwritingResult(input, "quote-003");
    expect(result.recommendation).toBe("decline");
  });

  it("returns review for borderline probability", () => {
    // probability >= 0.4 but reserves healthy and concentration OK
    const input = makeInput({
      probabilityOfDelay: 0.45,
      reserveSufficiencyAfter: 2.0,
      concentrationScore: 0.3,
    });

    const result = assembleUnderwritingResult(input, "quote-004");
    expect(result.recommendation).toBe("review");
  });

  it("returns review for borderline concentration", () => {
    const input = makeInput({
      concentrationScore: 0.75,
      reserveSufficiencyAfter: 2.0,
      probabilityOfDelay: 0.15,
    });

    const result = assembleUnderwritingResult(input, "quote-005");
    expect(result.recommendation).toBe("review");
  });

  it("returns review for borderline reserve sufficiency (1.0-1.5)", () => {
    const input = makeInput({
      reserveSufficiencyAfter: 1.3,
      probabilityOfDelay: 0.15,
      concentrationScore: 0.2,
    });

    const result = assembleUnderwritingResult(input, "quote-006");
    expect(result.recommendation).toBe("review");
  });

  it("includes all required fields in the result", () => {
    const input = makeInput({});
    const result = assembleUnderwritingResult(input, "quote-007");

    expect(result).toHaveProperty("quoteId");
    expect(result).toHaveProperty("coverageType");
    expect(result).toHaveProperty("probabilityOfTrigger");
    expect(result).toHaveProperty("expectedPayout");
    expect(result).toHaveProperty("expectedLoss");
    expect(result).toHaveProperty("riskLoad");
    expect(result).toHaveProperty("expenseLoad");
    expect(result).toHaveProperty("bufferLoad");
    expect(result).toHaveProperty("premium");
    expect(result).toHaveProperty("reserveImpact");
    expect(result).toHaveProperty("recommendation");
    expect(result).toHaveProperty("confidenceBand");
    expect(result).toHaveProperty("drivers");
    expect(result).toHaveProperty("warnings");
    expect(result).toHaveProperty("memoMarkdown");
  });

  it("generates markdown memo with recommendation", () => {
    const input = makeInput({});
    const result = assembleUnderwritingResult(input, "quote-008");

    expect(result.memoMarkdown).toContain("Underwriting Memo");
    expect(result.memoMarkdown).toContain("APPROVE");
  });

  it("adds reserve sufficiency warning when below 1.5", () => {
    const input = makeInput({
      reserveSufficiencyAfter: 1.3,
    });

    const result = assembleUnderwritingResult(input, "quote-009");
    expect(result.warnings.some((w) => w.includes("1.5 target"))).toBe(true);
  });

  it("adds high delay probability warning when above 50%", () => {
    const input = makeInput({
      probabilityOfDelay: 0.55,
      reserveSufficiencyAfter: 2.0,
    });

    const result = assembleUnderwritingResult(input, "quote-010");
    expect(result.warnings.some((w) => w.includes("High delay probability"))).toBe(true);
  });

  it("maps premium fields from PremiumResult correctly", () => {
    const input = makeInput({ premium: 150 });
    const result = assembleUnderwritingResult(input, "quote-011");

    expect(result.expectedLoss).toBe(50);
    expect(result.riskLoad).toBe(12.5);
    expect(result.expenseLoad).toBe(5);
    expect(result.bufferLoad).toBe(0);
    expect(result.premium).toBe(150);
  });
});

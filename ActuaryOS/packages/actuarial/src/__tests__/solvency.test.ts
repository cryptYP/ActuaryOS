import { describe, it, expect } from "vitest";
import {
  calculateSolvencyBuffer,
  calculateScenarioStress,
  runScenarioAnalysis,
  STRESS_MULTIPLIERS,
} from "../solvency";

describe("calculateSolvencyBuffer", () => {
  it("returns positive buffer when solvent", () => {
    expect(calculateSolvencyBuffer(10000, 6000)).toBe(4000);
  });

  it("returns zero when exactly balanced", () => {
    expect(calculateSolvencyBuffer(5000, 5000)).toBe(0);
  });

  it("returns negative buffer when insolvent", () => {
    expect(calculateSolvencyBuffer(3000, 5000)).toBe(-2000);
  });
});

describe("calculateScenarioStress", () => {
  it("applies normal multiplier (1.0x)", () => {
    expect(calculateScenarioStress(1000, "normal")).toBe(1000);
  });

  it("applies moderate multiplier (1.5x)", () => {
    expect(calculateScenarioStress(1000, "moderate")).toBe(1500);
  });

  it("applies severe multiplier (2.5x)", () => {
    expect(calculateScenarioStress(1000, "severe")).toBe(2500);
  });

  it("applies black_swan multiplier (4.0x)", () => {
    expect(calculateScenarioStress(1000, "black_swan")).toBe(4000);
  });

  it("handles zero base loss", () => {
    expect(calculateScenarioStress(0, "severe")).toBe(0);
  });
});

describe("STRESS_MULTIPLIERS", () => {
  it("has exactly 4 scenarios", () => {
    expect(Object.keys(STRESS_MULTIPLIERS)).toHaveLength(4);
  });

  it("multipliers are in ascending order", () => {
    expect(STRESS_MULTIPLIERS.normal).toBeLessThan(STRESS_MULTIPLIERS.moderate);
    expect(STRESS_MULTIPLIERS.moderate).toBeLessThan(STRESS_MULTIPLIERS.severe);
    expect(STRESS_MULTIPLIERS.severe).toBeLessThan(STRESS_MULTIPLIERS.black_swan);
  });
});

describe("runScenarioAnalysis", () => {
  it("returns all 4 scenarios", () => {
    const result = runScenarioAnalysis({
      baseExpectedLoss: 1000,
      availableReserves: 10000,
      existingLiabilities: 2000,
    });

    expect(result.scenarios).toHaveLength(4);
    expect(result.scenarios.map((s) => s.severity)).toEqual([
      "normal",
      "moderate",
      "severe",
      "black_swan",
    ]);
  });

  it("computes correct stressed losses", () => {
    const result = runScenarioAnalysis({
      baseExpectedLoss: 1000,
      availableReserves: 10000,
      existingLiabilities: 2000,
    });

    expect(result.scenarios[0]!.stressedLoss).toBe(1000);  // normal
    expect(result.scenarios[1]!.stressedLoss).toBe(1500);  // moderate
    expect(result.scenarios[2]!.stressedLoss).toBe(2500);  // severe
    expect(result.scenarios[3]!.stressedLoss).toBe(4000);  // black_swan
  });

  it("computes solvency buffers correctly", () => {
    const result = runScenarioAnalysis({
      baseExpectedLoss: 1000,
      availableReserves: 10000,
      existingLiabilities: 2000,
    });

    // normal: 10000 - (2000 + 1000) = 7000
    expect(result.scenarios[0]!.solvencyBuffer).toBe(7000);
    // moderate: 10000 - (2000 + 1500) = 6500
    expect(result.scenarios[1]!.solvencyBuffer).toBe(6500);
    // severe: 10000 - (2000 + 2500) = 5500
    expect(result.scenarios[2]!.solvencyBuffer).toBe(5500);
    // black_swan: 10000 - (2000 + 4000) = 4000
    expect(result.scenarios[3]!.solvencyBuffer).toBe(4000);
  });

  it("worst case is black_swan scenario", () => {
    const result = runScenarioAnalysis({
      baseExpectedLoss: 1000,
      availableReserves: 10000,
      existingLiabilities: 2000,
    });

    expect(result.worstCaseSolvencyBuffer).toBe(4000);
  });

  it("reports solvent under all scenarios when well-capitalised", () => {
    const result = runScenarioAnalysis({
      baseExpectedLoss: 500,
      availableReserves: 50000,
      existingLiabilities: 1000,
    });

    expect(result.isSolventUnderAllScenarios).toBe(true);
  });

  it("detects insolvency in severe scenarios", () => {
    const result = runScenarioAnalysis({
      baseExpectedLoss: 3000,
      availableReserves: 5000,
      existingLiabilities: 2000,
    });

    // normal: 5000 - (2000 + 3000) = 0 => solvent (barely)
    // moderate: 5000 - (2000 + 4500) = -1500 => insolvent
    expect(result.scenarios[0]!.isSolvent).toBe(true);
    expect(result.scenarios[1]!.isSolvent).toBe(false);
    expect(result.isSolventUnderAllScenarios).toBe(false);
  });

  it("solvency buffers decrease with severity", () => {
    const result = runScenarioAnalysis({
      baseExpectedLoss: 1000,
      availableReserves: 10000,
      existingLiabilities: 2000,
    });

    for (let i = 1; i < result.scenarios.length; i++) {
      expect(result.scenarios[i]!.solvencyBuffer).toBeLessThan(
        result.scenarios[i - 1]!.solvencyBuffer,
      );
    }
  });
});

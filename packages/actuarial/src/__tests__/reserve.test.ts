import { describe, it, expect } from "vitest";
import {
  calculateLossRatio,
  calculateReserveSufficiency,
  assessReserveImpact,
} from "../reserve";

describe("calculateLossRatio", () => {
  it("computes basic loss ratio", () => {
    expect(calculateLossRatio(300, 1000)).toBe(0.3);
  });

  it("returns Infinity when earned premium is zero and claims exist", () => {
    expect(calculateLossRatio(100, 0)).toBe(Infinity);
  });

  it("returns 0 when both claims and premium are zero", () => {
    expect(calculateLossRatio(0, 0)).toBe(0);
  });

  it("returns 0 when claims are zero", () => {
    expect(calculateLossRatio(0, 500)).toBe(0);
  });

  it("handles loss ratio > 1 (unprofitable)", () => {
    expect(calculateLossRatio(1500, 1000)).toBe(1.5);
  });
});

describe("calculateReserveSufficiency", () => {
  it("returns healthy ratio (> 1.5)", () => {
    // 10000 / 5000 = 2.0
    expect(calculateReserveSufficiency(10000, 5000)).toBe(2.0);
  });

  it("returns warning ratio (1.0 - 1.5)", () => {
    // 6000 / 5000 = 1.2
    expect(calculateReserveSufficiency(6000, 5000)).toBe(1.2);
  });

  it("returns critical ratio (< 1.0)", () => {
    // 3000 / 5000 = 0.6
    expect(calculateReserveSufficiency(3000, 5000)).toBe(0.6);
  });

  it("returns Infinity when liabilities are zero", () => {
    expect(calculateReserveSufficiency(5000, 0)).toBe(Infinity);
  });

  it("returns exactly 1.0 when reserves equal liabilities", () => {
    expect(calculateReserveSufficiency(5000, 5000)).toBe(1.0);
  });
});

describe("assessReserveImpact", () => {
  it("computes before/after sufficiency correctly", () => {
    const impact = assessReserveImpact({
      currentAvailableReserves: 10000,
      currentLockedReserves: 2000,
      newPolicyExpectedLoss: 500,
      newPolicyPayout: 2000,
      existingExpectedLiabilities: 4000,
    });

    // Before: 10000 / 4000 = 2.5
    expect(impact.reserveSufficiencyBefore).toBe(2.5);

    // After available: 10000 - 500 = 9500
    // After liabilities: 4000 + 2000 = 6000
    // After sufficiency: 9500 / 6000 ≈ 1.5833
    expect(impact.reserveSufficiencyAfter).toBeCloseTo(1.5833, 3);

    // New outstanding liabilities
    expect(impact.newExpectedOutstandingLiabilities).toBe(6000);
  });

  it("computes solvency buffers correctly", () => {
    const impact = assessReserveImpact({
      currentAvailableReserves: 10000,
      currentLockedReserves: 2000,
      newPolicyExpectedLoss: 500,
      newPolicyPayout: 2000,
      existingExpectedLiabilities: 4000,
    });

    // Before: (10000 + 2000) - 4000 = 8000
    expect(impact.solvencyBufferBefore).toBe(8000);

    // After: (9500 + 2000 + 500) - 6000 = 6000
    expect(impact.solvencyBufferAfter).toBe(6000);
  });

  it("shows sufficiency decreasing after new policy", () => {
    const impact = assessReserveImpact({
      currentAvailableReserves: 5000,
      currentLockedReserves: 1000,
      newPolicyExpectedLoss: 200,
      newPolicyPayout: 1000,
      existingExpectedLiabilities: 2000,
    });

    expect(impact.reserveSufficiencyAfter).toBeLessThan(
      impact.reserveSufficiencyBefore,
    );
  });

  it("handles zero existing liabilities", () => {
    const impact = assessReserveImpact({
      currentAvailableReserves: 10000,
      currentLockedReserves: 0,
      newPolicyExpectedLoss: 100,
      newPolicyPayout: 500,
      existingExpectedLiabilities: 0,
    });

    expect(impact.reserveSufficiencyBefore).toBe(Infinity);
    // After: 9900 / 500 = 19.8
    expect(impact.reserveSufficiencyAfter).toBe(19.8);
  });
});

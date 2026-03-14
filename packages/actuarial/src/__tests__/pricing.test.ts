import { describe, it, expect } from "vitest";
import { calculateExpectedLoss, calculatePremium } from "../pricing";

describe("calculateExpectedLoss", () => {
  it("computes basic multiplication", () => {
    expect(calculateExpectedLoss(0.2, 1000)).toBe(200);
  });

  it("returns 0 for zero probability", () => {
    expect(calculateExpectedLoss(0, 5000)).toBe(0);
  });

  it("returns 0 for zero payout", () => {
    expect(calculateExpectedLoss(0.5, 0)).toBe(0);
  });

  it("handles high probability", () => {
    expect(calculateExpectedLoss(0.95, 1000)).toBeCloseTo(950);
  });

  it("handles fractional values precisely", () => {
    expect(calculateExpectedLoss(0.123, 456.78)).toBeCloseTo(56.18394, 4);
  });
});

describe("calculatePremium", () => {
  it("computes correct premium build-up for a basic case", () => {
    // P(trigger) = 0.20, payout = 1000, riskLoad = 0.25, expense = 0.08, buffer = 0
    const result = calculatePremium({
      probabilityOfTrigger: 0.2,
      expectedPayout: 1000,
      riskLoadFactor: 0.25,
      expenseRatio: 0.08,
      reserveDeficitContribution: 0,
    });

    // expectedLoss = 0.2 * 1000 = 200
    expect(result.expectedLoss).toBe(200);
    // riskLoad = 200 * 0.25 = 50
    expect(result.riskLoad).toBe(50);
    // expenseLoad = (200 + 50) * 0.08 = 20
    expect(result.expenseLoad).toBe(20);
    // bufferLoad = 0
    expect(result.bufferLoad).toBe(0);
    // premium = 200 + 50 + 20 + 0 = 270
    expect(result.premium).toBe(270);
  });

  it("includes buffer load from reserve deficit contribution", () => {
    const result = calculatePremium({
      probabilityOfTrigger: 0.1,
      expectedPayout: 500,
      riskLoadFactor: 0.20,
      expenseRatio: 0.08,
      reserveDeficitContribution: 15,
    });

    // expectedLoss = 50
    expect(result.expectedLoss).toBe(50);
    // riskLoad = 50 * 0.2 = 10
    expect(result.riskLoad).toBe(10);
    // expenseLoad = (50 + 10) * 0.08 = 4.8
    expect(result.expenseLoad).toBeCloseTo(4.8);
    // bufferLoad = 15
    expect(result.bufferLoad).toBe(15);
    // premium = 50 + 10 + 4.8 + 15 = 79.8
    expect(result.premium).toBeCloseTo(79.8);
  });

  it("handles zero risk load factor", () => {
    const result = calculatePremium({
      probabilityOfTrigger: 0.3,
      expectedPayout: 2000,
      riskLoadFactor: 0,
      expenseRatio: 0.08,
      reserveDeficitContribution: 0,
    });

    expect(result.expectedLoss).toBe(600);
    expect(result.riskLoad).toBe(0);
    // expenseLoad = 600 * 0.08 = 48
    expect(result.expenseLoad).toBe(48);
    expect(result.premium).toBe(648);
  });

  it("handles zero probability — premium is only buffer", () => {
    const result = calculatePremium({
      probabilityOfTrigger: 0,
      expectedPayout: 1000,
      riskLoadFactor: 0.25,
      expenseRatio: 0.08,
      reserveDeficitContribution: 10,
    });

    expect(result.expectedLoss).toBe(0);
    expect(result.riskLoad).toBe(0);
    expect(result.expenseLoad).toBe(0);
    expect(result.bufferLoad).toBe(10);
    expect(result.premium).toBe(10);
  });

  it("handles maximum risk load factor", () => {
    const result = calculatePremium({
      probabilityOfTrigger: 0.5,
      expectedPayout: 1000,
      riskLoadFactor: 0.40,
      expenseRatio: 0.08,
      reserveDeficitContribution: 0,
    });

    // expectedLoss = 500
    // riskLoad = 500 * 0.4 = 200
    // expenseLoad = 700 * 0.08 = 56
    // premium = 500 + 200 + 56 = 756
    expect(result.expectedLoss).toBe(500);
    expect(result.riskLoad).toBe(200);
    expect(result.expenseLoad).toBe(56);
    expect(result.premium).toBe(756);
  });

  it("returns all fields in the result object", () => {
    const result = calculatePremium({
      probabilityOfTrigger: 0.1,
      expectedPayout: 100,
      riskLoadFactor: 0.15,
      expenseRatio: 0.08,
      reserveDeficitContribution: 5,
    });

    expect(result).toHaveProperty("expectedLoss");
    expect(result).toHaveProperty("riskLoad");
    expect(result).toHaveProperty("expenseLoad");
    expect(result).toHaveProperty("bufferLoad");
    expect(result).toHaveProperty("premium");
    expect(result.premium).toBe(
      result.expectedLoss + result.riskLoad + result.expenseLoad + result.bufferLoad,
    );
  });
});

import { describe, it, expect } from "vitest";
import { assessFlightRisk } from "../flight-risk";

describe("assessFlightRisk", () => {
  it("passes through basic delay rate with neutral factors", () => {
    const result = assessFlightRisk({
      airline: "ZZ", // unknown airline => factor 1.0
      route: "JFK-LAX",
      departureDate: "2026-04-15", // April => factor 1.0
      historicalDelayRate: 0.20,
      weatherRiskScore: 0, // => weather factor 1.0
    });

    // 0.20 * 1.0 * 1.0 * 1.0 = 0.20
    expect(result.probabilityOfDelay).toBeCloseTo(0.20);
    expect(result.adjustedRate).toBeCloseTo(0.20);
  });

  it("applies December seasonal factor", () => {
    const result = assessFlightRisk({
      airline: "ZZ",
      route: "JFK-LAX",
      departureDate: "2026-12-20", // December => factor 1.30
      historicalDelayRate: 0.20,
      weatherRiskScore: 0,
    });

    expect(result.seasonalFactor).toBe(1.30);
    // 0.20 * 1.30 = 0.26
    expect(result.probabilityOfDelay).toBeCloseTo(0.26);
  });

  it("applies January seasonal factor", () => {
    const result = assessFlightRisk({
      airline: "ZZ",
      route: "JFK-LAX",
      departureDate: "2026-01-10", // January => factor 1.25
      historicalDelayRate: 0.15,
      weatherRiskScore: 0,
    });

    expect(result.seasonalFactor).toBe(1.25);
    expect(result.probabilityOfDelay).toBeCloseTo(0.1875);
  });

  it("amplifies probability with weather risk", () => {
    const result = assessFlightRisk({
      airline: "ZZ",
      route: "JFK-LAX",
      departureDate: "2026-04-15", // neutral season
      historicalDelayRate: 0.20,
      weatherRiskScore: 0.5, // => weather factor 1.5
    });

    expect(result.weatherFactor).toBe(1.5);
    // 0.20 * 1.0 * 1.0 * 1.5 = 0.30
    expect(result.probabilityOfDelay).toBeCloseTo(0.30);
  });

  it("looks up Delta airline factor (better reliability)", () => {
    const result = assessFlightRisk({
      airline: "DL",
      route: "JFK-LAX",
      departureDate: "2026-04-15",
      historicalDelayRate: 0.20,
      weatherRiskScore: 0,
    });

    expect(result.airlineFactor).toBe(0.90);
    // 0.20 * 1.0 * 0.90 * 1.0 = 0.18
    expect(result.probabilityOfDelay).toBeCloseTo(0.18);
  });

  it("looks up United airline factor (worse reliability)", () => {
    const result = assessFlightRisk({
      airline: "UA",
      route: "JFK-LAX",
      departureDate: "2026-04-15",
      historicalDelayRate: 0.20,
      weatherRiskScore: 0,
    });

    expect(result.airlineFactor).toBe(1.15);
    // 0.20 * 1.0 * 1.15 * 1.0 = 0.23
    expect(result.probabilityOfDelay).toBeCloseTo(0.23);
  });

  it("caps probability at 0.95", () => {
    const result = assessFlightRisk({
      airline: "UA", // 1.15
      route: "JFK-LAX",
      departureDate: "2026-12-20", // 1.30
      historicalDelayRate: 0.70,
      weatherRiskScore: 0.8, // 1.8
    });

    // uncapped: 0.70 * 1.30 * 1.15 * 1.8 = 1.8837 => capped at 0.95
    expect(result.adjustedRate).toBeGreaterThan(0.95);
    expect(result.probabilityOfDelay).toBe(0.95);
    expect(result.drivers.some((d) => d.includes("capped"))).toBe(true);
  });

  it("assigns high confidence for moderate historical rate and low weather", () => {
    const result = assessFlightRisk({
      airline: "DL",
      route: "JFK-LAX",
      departureDate: "2026-04-15",
      historicalDelayRate: 0.15,
      weatherRiskScore: 0.1,
    });

    expect(result.confidenceBand).toBe("high");
  });

  it("assigns low confidence for very low historical rate", () => {
    const result = assessFlightRisk({
      airline: "DL",
      route: "JFK-LAX",
      departureDate: "2026-04-15",
      historicalDelayRate: 0.01,
      weatherRiskScore: 0,
    });

    expect(result.confidenceBand).toBe("low");
  });

  it("assigns low confidence for very high weather risk", () => {
    const result = assessFlightRisk({
      airline: "DL",
      route: "JFK-LAX",
      departureDate: "2026-04-15",
      historicalDelayRate: 0.20,
      weatherRiskScore: 0.9,
    });

    expect(result.confidenceBand).toBe("low");
  });

  it("reports seasonal risk in drivers when elevated", () => {
    const result = assessFlightRisk({
      airline: "ZZ",
      route: "JFK-LAX",
      departureDate: "2026-12-20",
      historicalDelayRate: 0.10,
      weatherRiskScore: 0,
    });

    expect(result.drivers.some((d) => d.includes("Seasonal"))).toBe(true);
  });

  it("reports weather risk in drivers when elevated", () => {
    const result = assessFlightRisk({
      airline: "ZZ",
      route: "JFK-LAX",
      departureDate: "2026-04-15",
      historicalDelayRate: 0.10,
      weatherRiskScore: 0.5,
    });

    expect(result.drivers.some((d) => d.includes("Weather"))).toBe(true);
  });

  it("combines all factors correctly", () => {
    const result = assessFlightRisk({
      airline: "UA", // 1.15
      route: "JFK-LAX",
      departureDate: "2026-07-15", // July => 1.15
      historicalDelayRate: 0.25,
      weatherRiskScore: 0.3, // => 1.3
    });

    const expected = 0.25 * 1.15 * 1.15 * 1.3;
    expect(result.adjustedRate).toBeCloseTo(expected, 6);
    expect(result.probabilityOfDelay).toBeCloseTo(Math.min(expected, 0.95));
  });
});

import { describe, it, expect } from "vitest";
import { calculateConcentrationScore } from "../concentration";
import type { PolicyConcentrationInput } from "../concentration";

describe("calculateConcentrationScore", () => {
  it("returns score 0 with no existing policies", () => {
    const result = calculateConcentrationScore([], {
      route: "JFK-LAX",
      airline: "UA",
      departureDate: "2026-07-15",
    });

    expect(result.score).toBe(0);
    expect(result.routeConcentration).toBe(0);
    expect(result.airlineConcentration).toBe(0);
    expect(result.dateConcentration).toBe(0);
    expect(result.warnings).toHaveLength(0);
  });

  it("shows high route concentration when all policies share the same route", () => {
    const existing: PolicyConcentrationInput[] = [
      { route: "JFK-LAX", airline: "DL", departureDate: "2026-07-10" },
      { route: "JFK-LAX", airline: "AA", departureDate: "2026-07-12" },
      { route: "JFK-LAX", airline: "UA", departureDate: "2026-07-14" },
    ];

    const result = calculateConcentrationScore(existing, {
      route: "JFK-LAX",
      airline: "B6",
      departureDate: "2026-07-20",
    });

    // All 3 existing match JFK-LAX => routeConcentration = 1.0
    expect(result.routeConcentration).toBe(1.0);
    // No airline match => 0
    expect(result.airlineConcentration).toBe(0);
    // Route warning expected
    expect(result.warnings.some((w) => w.includes("route"))).toBe(true);
  });

  it("shows high airline concentration when all policies share the same airline", () => {
    const existing: PolicyConcentrationInput[] = [
      { route: "JFK-LAX", airline: "UA", departureDate: "2026-07-10" },
      { route: "SFO-ORD", airline: "UA", departureDate: "2026-07-12" },
      { route: "LAX-MIA", airline: "UA", departureDate: "2026-07-14" },
    ];

    const result = calculateConcentrationScore(existing, {
      route: "BOS-ATL",
      airline: "UA",
      departureDate: "2026-08-01",
    });

    expect(result.airlineConcentration).toBe(1.0);
    expect(result.routeConcentration).toBe(0);
    expect(result.warnings.some((w) => w.includes("airline"))).toBe(true);
  });

  it("returns low score with a mixed portfolio", () => {
    const existing: PolicyConcentrationInput[] = [
      { route: "JFK-LAX", airline: "DL", departureDate: "2026-06-01" },
      { route: "SFO-ORD", airline: "UA", departureDate: "2026-07-15" },
      { route: "LAX-MIA", airline: "AA", departureDate: "2026-08-20" },
      { route: "BOS-ATL", airline: "SW", departureDate: "2026-09-10" },
    ];

    const result = calculateConcentrationScore(existing, {
      route: "SEA-DEN",
      airline: "B6",
      departureDate: "2026-10-05",
    });

    // No matches on any dimension
    expect(result.score).toBe(0);
    expect(result.warnings).toHaveLength(0);
  });

  it("detects high date concentration when policies cluster on same date", () => {
    const existing: PolicyConcentrationInput[] = [
      { route: "JFK-LAX", airline: "DL", departureDate: "2026-07-15" },
      { route: "SFO-ORD", airline: "UA", departureDate: "2026-07-15" },
      { route: "LAX-MIA", airline: "AA", departureDate: "2026-07-15" },
      { route: "BOS-ATL", airline: "SW", departureDate: "2026-07-15" },
    ];

    const result = calculateConcentrationScore(existing, {
      route: "SEA-DEN",
      airline: "B6",
      departureDate: "2026-07-15",
    });

    // All 4 existing match the date => dateConcentration = 1.0
    expect(result.dateConcentration).toBe(1.0);
    expect(result.warnings.some((w) => w.includes("date"))).toBe(true);
  });

  it("counts adjacent dates as partial matches", () => {
    const existing: PolicyConcentrationInput[] = [
      { route: "JFK-LAX", airline: "DL", departureDate: "2026-07-14" },
      { route: "SFO-ORD", airline: "UA", departureDate: "2026-07-16" },
    ];

    const result = calculateConcentrationScore(existing, {
      route: "SEA-DEN",
      airline: "B6",
      departureDate: "2026-07-15",
    });

    // Both within +/- 1 day => each 0.5, total = 1.0, / 2 = 0.5
    expect(result.dateConcentration).toBe(0.5);
  });

  it("includes weather corridor in the score when provided", () => {
    const existing: PolicyConcentrationInput[] = [
      { route: "JFK-LAX", airline: "DL", departureDate: "2026-06-01", weatherCorridor: "northeast" },
      { route: "SFO-ORD", airline: "UA", departureDate: "2026-06-15", weatherCorridor: "northeast" },
    ];

    const result = calculateConcentrationScore(existing, {
      route: "BOS-ATL",
      airline: "B6",
      departureDate: "2026-08-01",
      weatherCorridor: "northeast",
    });

    // Weather corridor match: 2/2 = 1.0, contributes 0.10 to overall score
    expect(result.score).toBeGreaterThan(0);
  });

  it("generates overall concentration warning above 0.7", () => {
    const existing: PolicyConcentrationInput[] = [
      { route: "JFK-LAX", airline: "UA", departureDate: "2026-07-15" },
      { route: "JFK-LAX", airline: "UA", departureDate: "2026-07-15" },
      { route: "JFK-LAX", airline: "UA", departureDate: "2026-07-15" },
    ];

    const result = calculateConcentrationScore(existing, {
      route: "JFK-LAX",
      airline: "UA",
      departureDate: "2026-07-15",
    });

    // route=1.0, airline=1.0, date=1.0 => 0.35+0.30+0.25 = 0.90
    expect(result.score).toBeGreaterThan(0.7);
    expect(result.warnings.some((w) => w.includes("70%"))).toBe(true);
  });
});

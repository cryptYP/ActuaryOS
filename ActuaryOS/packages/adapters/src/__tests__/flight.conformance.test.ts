import { describe, it, expect, beforeEach } from "vitest";
import { MockFlightDataAdapter } from "../flight/mock";

describe("FlightDataAdapter conformance (MockFlightDataAdapter)", () => {
  let adapter: MockFlightDataAdapter;

  beforeEach(() => {
    adapter = new MockFlightDataAdapter();
  });

  describe("getFlightStatus", () => {
    it("UA flights are delayed (45 min)", async () => {
      const status = await adapter.getFlightStatus("UA1234", "2026-03-15");

      expect(status.flightNumber).toBe("UA1234");
      expect(status.airline).toBe("United Airlines");
      expect(status.delayMinutes).toBe(45);
      expect(status.status).toBe("departed");
      expect(status.source).toBe("mock");
      expect(status.scheduledDeparture).toBeInstanceOf(Date);
      expect(status.actualDeparture).toBeInstanceOf(Date);
    });

    it("DL flights are on time (0 min delay)", async () => {
      const status = await adapter.getFlightStatus("DL567", "2026-03-15");

      expect(status.airline).toBe("Delta Air Lines");
      expect(status.delayMinutes).toBe(0);
      expect(status.status).toBe("departed");
    });

    it("AA flights have severe delay (120 min)", async () => {
      const status = await adapter.getFlightStatus("AA890", "2026-03-15");

      expect(status.airline).toBe("American Airlines");
      expect(status.delayMinutes).toBe(120);
    });

    it("SW flights are cancelled", async () => {
      const status = await adapter.getFlightStatus("SW111", "2026-03-15");

      expect(status.airline).toBe("Southwest Airlines");
      expect(status.status).toBe("cancelled");
      expect(status.actualDeparture).toBeNull();
    });

    it("unknown airlines get default 15 min delay", async () => {
      const status = await adapter.getFlightStatus("XX999", "2026-03-15");

      expect(status.delayMinutes).toBe(15);
      expect(status.status).toBe("departed");
    });
  });

  describe("getHistoricalDelayRate", () => {
    it("UA has 0.22 delay rate and 0.03 cancellation rate", async () => {
      const rate = await adapter.getHistoricalDelayRate(
        "UA1234",
        "SFO",
        "JFK"
      );

      expect(rate.flightNumber).toBe("UA1234");
      expect(rate.delayProbability).toBe(0.22);
      expect(rate.cancellationRate).toBe(0.03);
      expect(rate.sampleSize).toBe(15000);
      expect(rate.origin).toBe("SFO");
      expect(rate.destination).toBe("JFK");
    });

    it("DL has 0.12 delay rate and 0.01 cancellation rate", async () => {
      const rate = await adapter.getHistoricalDelayRate(
        "DL567",
        "ATL",
        "LAX"
      );

      expect(rate.delayProbability).toBe(0.12);
      expect(rate.cancellationRate).toBe(0.01);
    });

    it("AA has 0.18 delay rate and 0.025 cancellation rate", async () => {
      const rate = await adapter.getHistoricalDelayRate(
        "AA890",
        "DFW",
        "ORD"
      );

      expect(rate.delayProbability).toBe(0.18);
      expect(rate.cancellationRate).toBe(0.025);
    });

    it("SW has 0.20 delay rate and 0.04 cancellation rate", async () => {
      const rate = await adapter.getHistoricalDelayRate(
        "SW111",
        "MDW",
        "DEN"
      );

      expect(rate.delayProbability).toBe(0.2);
      expect(rate.cancellationRate).toBe(0.04);
    });

    it("unknown airlines get default rates", async () => {
      const rate = await adapter.getHistoricalDelayRate(
        "XX999",
        "LAX",
        "SFO"
      );

      expect(rate.delayProbability).toBe(0.17);
      expect(rate.cancellationRate).toBe(0.02);
    });

    it("includes seasonal factors in byMonth", async () => {
      const rate = await adapter.getHistoricalDelayRate(
        "UA1234",
        "SFO",
        "JFK"
      );

      expect(rate.byMonth).toBeDefined();
      expect(Object.keys(rate.byMonth).length).toBe(12);

      // December (month 11) should have highest seasonal factor (1.3)
      const december = rate.byMonth["11"];
      const april = rate.byMonth["4"];
      expect(december).toBeDefined();
      expect(april).toBeDefined();
      expect(december!.delayProbability).toBeGreaterThan(
        april!.delayProbability
      );
    });
  });

  describe("getWeatherRisk", () => {
    it("winter months have high risk score (0.4)", async () => {
      // January
      const jan = await adapter.getWeatherRisk("SFO", "2026-01-15");
      expect(jan.riskScore).toBe(0.4);
      expect(jan.factors).toContain("Winter weather");
      expect(jan.factors).toContain("De-icing delays");

      // December
      const dec = await adapter.getWeatherRisk("SFO", "2026-12-15");
      expect(dec.riskScore).toBe(0.4);
    });

    it("summer months have medium risk score (0.3)", async () => {
      // July
      const jul = await adapter.getWeatherRisk("ATL", "2026-07-15");
      expect(jul.riskScore).toBe(0.3);
      expect(jul.factors).toContain("Thunderstorm season");
      expect(jul.factors).toContain("Heat restrictions");
    });

    it("shoulder months have low risk score (0.15)", async () => {
      // April
      const apr = await adapter.getWeatherRisk("ORD", "2026-04-15");
      expect(apr.riskScore).toBe(0.15);
      expect(apr.factors).toContain("Normal conditions");
    });

    it("returns correct airport and date", async () => {
      const risk = await adapter.getWeatherRisk("JFK", "2026-09-20");
      expect(risk.airport).toBe("JFK");
      expect(risk.date).toBe("2026-09-20");
      expect(risk.source).toBe("mock");
    });
  });
});

// ---------------------------------------------------------------------------
// Tests for MockAIProvider
// ---------------------------------------------------------------------------

import { describe, it, expect, beforeEach } from "vitest";
import { MockAIProvider } from "../mock";

describe("MockAIProvider", () => {
  let provider: MockAIProvider;

  beforeEach(() => {
    provider = new MockAIProvider("test-mock");
  });

  describe("generateMemo", () => {
    it("returns markdown with underwriting sections", async () => {
      const result = await provider.generateMemo({
        memoType: "underwriting",
        systemPrompt: "You are an actuary.",
        context: {
          data: {
            flightNumber: "AA100",
            airline: "American Airlines",
            route: "JFK-LHR",
            probability: 0.12,
            premium: 45.0,
            expectedLoss: 30.0,
            recommendation: "approve",
            confidenceBand: "high",
            drivers: ["Historical delay rate", "Seasonal pattern"],
            warnings: [],
          },
        },
      });

      expect(result.markdown).toContain("## Underwriting Assessment");
      expect(result.markdown).toContain("### Summary");
      expect(result.markdown).toContain("### Key Risk Drivers");
      expect(result.markdown).toContain("### Premium Adequacy Analysis");
      expect(result.markdown).toContain("### Reserve Impact Assessment");
      expect(result.markdown).toContain("### Concentration Risk");
      expect(result.markdown).toContain("### Scenario Sensitivity");
      expect(result.markdown).toContain("### Recommendation with Rationale");
      expect(result.markdown).toContain("### Caveats");
      expect(result.markdown).toContain("AA100");
      expect(result.markdown).toContain("APPROVE");
      expect(result.model).toBe("test-mock");
    });

    it("returns markdown with reserve sections", async () => {
      const result = await provider.generateMemo({
        memoType: "reserve",
        systemPrompt: "You are an actuary.",
        context: {
          data: {
            poolName: "Flight Delay Pool A",
            availableReserves: 100000,
            lockedReserves: 45000,
            reserveSufficiency: 1.15,
            solvencyBuffer: 0.25,
            lossRatio: 0.55,
            activePolicies: 120,
            totalLiabilities: 87000,
            scenarioResults: [
              {
                severity: "moderate",
                stressedLiabilities: 110000,
                buffer: 0.18,
              },
              {
                severity: "severe",
                stressedLiabilities: 150000,
                buffer: 0.05,
              },
            ],
          },
        },
      });

      expect(result.markdown).toContain("## Reserve Health Analysis");
      expect(result.markdown).toContain("### Summary");
      expect(result.markdown).toContain("### Reserve Adequacy");
      expect(result.markdown).toContain("### Solvency Analysis");
      expect(result.markdown).toContain("### Loss Ratio Commentary");
      expect(result.markdown).toContain("### Stress Test Results");
      expect(result.markdown).toContain("### Recommendations");
      expect(result.markdown).toContain("### Risk Flags");
      expect(result.markdown).toContain("Flight Delay Pool A");
    });

    it("returns markdown with claims sections", async () => {
      const result = await provider.generateMemo({
        memoType: "claims",
        systemPrompt: "You are a claims analyst.",
        context: {
          data: {
            policyId: "pol-001",
            flightNumber: "UA456",
            triggerThreshold: 120,
            actualDelay: 180,
            triggerMet: true,
            payoutAmount: 500,
            policyPremium: 45,
            poolLossRatio: 0.62,
          },
        },
      });

      expect(result.markdown).toContain("## Claims Decision Report");
      expect(result.markdown).toContain("### Summary");
      expect(result.markdown).toContain("### Trigger Evaluation");
      expect(result.markdown).toContain("### Payout Determination");
      expect(result.markdown).toContain("### Financial Impact");
      expect(result.markdown).toContain("### Decision");
      expect(result.markdown).toContain("APPROVED");
      expect(result.markdown).toContain("UA456");
    });

    it("handles unknown memo types gracefully", async () => {
      const result = await provider.generateMemo({
        memoType: "custom-analysis",
        systemPrompt: "Analyze this.",
        context: { foo: "bar" },
      });

      expect(result.markdown).toContain("custom-analysis");
      expect(result.markdown).toContain("Memo");
    });
  });

  describe("generateText", () => {
    it("returns a non-empty string", async () => {
      const result = await provider.generateText({
        prompt: "Explain reserve sufficiency.",
        systemPrompt: "You are an actuary.",
      });

      expect(result.text).toBeTruthy();
      expect(result.text.length).toBeGreaterThan(0);
      expect(result.model).toBe("test-mock");
    });
  });

  describe("generateStructured", () => {
    it("returns a default object based on schema", async () => {
      const result = await provider.generateStructured({
        prompt: "Extract features.",
        systemPrompt: "Extract structured data.",
        schema: {
          type: "object",
          properties: {
            flightNumber: { type: "string" },
            delayMinutes: { type: "number" },
            isCancelled: { type: "boolean" },
          },
        },
      });

      const data = result.data as Record<string, unknown>;
      expect(data).toHaveProperty("flightNumber");
      expect(data).toHaveProperty("delayMinutes");
      expect(data).toHaveProperty("isCancelled");
      expect(typeof data["flightNumber"]).toBe("string");
      expect(typeof data["delayMinutes"]).toBe("number");
      expect(typeof data["isCancelled"]).toBe("boolean");
    });
  });

  describe("call count tracking", () => {
    it("starts at zero", () => {
      expect(provider.callCount).toBe(0);
    });

    it("increments on each call", async () => {
      await provider.generateText({
        prompt: "test",
        systemPrompt: "test",
      });
      expect(provider.callCount).toBe(1);

      await provider.generateMemo({
        memoType: "underwriting",
        systemPrompt: "test",
        context: {},
      });
      expect(provider.callCount).toBe(2);

      await provider.generateStructured({
        prompt: "test",
        systemPrompt: "test",
        schema: { type: "object", properties: {} },
      });
      expect(provider.callCount).toBe(3);
    });

    it("resets properly", async () => {
      await provider.generateText({
        prompt: "test",
        systemPrompt: "test",
      });
      await provider.generateText({
        prompt: "test",
        systemPrompt: "test",
      });
      expect(provider.callCount).toBe(2);

      provider.resetCallCount();
      expect(provider.callCount).toBe(0);
    });
  });
});

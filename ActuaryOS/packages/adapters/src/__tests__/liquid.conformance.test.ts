import { describe, it, expect, beforeEach } from "vitest";
import { MockLiquidAdapter } from "../liquid/mock";

describe("LiquidAdapter conformance (MockLiquidAdapter)", () => {
  let adapter: MockLiquidAdapter;

  beforeEach(() => {
    adapter = new MockLiquidAdapter();
  });

  it("quoteReserveDeployment returns valid quote with correct math", async () => {
    const quote = await adapter.quoteReserveDeployment({
      poolId: "POOL_001",
      notional: 25000,
      strategy: "balanced",
    });

    expect(quote.quoteId).toMatch(/^DEPLOY_QUOTE_/);
    expect(quote.notional).toBe(25000);
    expect(quote.estimatedCost).toBe(25000 * 0.002); // 20bps
    expect(quote.estimatedSlippage).toBe(25000 * 0.001); // 10bps
    expect(quote.estimatedYield).toBe(25000 * 0.062); // balanced strategy
    expect(quote.liquidityWarning).toBe(""); // under 50k threshold
    expect(quote.expiresAt).toBeInstanceOf(Date);
    expect(quote.expiresAt.getTime()).toBeGreaterThan(Date.now());
  });

  it("liquidityWarning triggers when notional > 50000", async () => {
    const quote = await adapter.quoteReserveDeployment({
      poolId: "POOL_001",
      notional: 75000,
      strategy: "conservative",
    });

    expect(quote.liquidityWarning).toBeTruthy();
    expect(quote.liquidityWarning.length).toBeGreaterThan(0);
  });

  it("executeReserveDeployment returns execution result", async () => {
    const quote = await adapter.quoteReserveDeployment({
      poolId: "POOL_001",
      notional: 10000,
      strategy: "aggressive",
    });

    const result = await adapter.executeReserveDeployment(quote.quoteId);

    expect(result.executionId).toMatch(/^DEPLOY_EXEC_/);
    expect(result.executedNotional).toBe(10000);
    expect(result.actualCost).toBeGreaterThan(0);
    expect(result.actualSlippage).toBeGreaterThan(0);
    expect(result.status).toBe("completed");
    expect(result.txHash).toBeTruthy();
  });

  it("executeReserveDeployment throws for unknown quote", async () => {
    await expect(
      adapter.executeReserveDeployment("NONEXISTENT")
    ).rejects.toThrow("Deployment quote not found");
  });

  it("quoteReserveUnwind works", async () => {
    const quote = await adapter.quoteReserveUnwind({
      poolId: "POOL_001",
      notional: 15000,
    });

    expect(quote.quoteId).toMatch(/^UNWIND_QUOTE_/);
    expect(quote.notional).toBe(15000);
    expect(quote.estimatedProceeds).toBeLessThan(15000);
    expect(quote.estimatedSlippage).toBeGreaterThan(0);
    expect(quote.expiresAt).toBeInstanceOf(Date);
  });

  it("executeReserveUnwind returns execution", async () => {
    const quote = await adapter.quoteReserveUnwind({
      poolId: "POOL_001",
      notional: 20000,
    });

    const result = await adapter.executeReserveUnwind(quote.quoteId);

    expect(result.executionId).toMatch(/^UNWIND_EXEC_/);
    expect(result.executedNotional).toBe(20000);
    expect(result.actualProceeds).toBeGreaterThan(0);
    expect(result.status).toBe("completed");
    expect(result.txHash).toBeTruthy();
  });

  it("getExecutionStatus returns stored execution", async () => {
    const quote = await adapter.quoteReserveDeployment({
      poolId: "POOL_001",
      notional: 5000,
      strategy: "conservative",
    });

    const exec = await adapter.executeReserveDeployment(quote.quoteId);
    const status = await adapter.getExecutionStatus(exec.executionId);

    expect(status.executionId).toBe(exec.executionId);
    expect(status.status).toBe("completed");
    expect(status.executedNotional).toBe(5000);
    expect(status.txHash).toBeTruthy();
    expect(status.completedAt).toBeInstanceOf(Date);
  });

  it("getExecutionStatus throws for unknown execution", async () => {
    await expect(
      adapter.getExecutionStatus("NONEXISTENT")
    ).rejects.toThrow("Execution not found");
  });

  it("getMarketSnapshot returns snapshot with liquidity data", async () => {
    const snapshot = await adapter.getMarketSnapshot();

    expect(snapshot.timestamp).toBeInstanceOf(Date);
    expect(snapshot.totalLiquidity).toBeGreaterThan(0);
    expect(snapshot.availableLiquidity).toBeGreaterThan(0);
    expect(snapshot.availableLiquidity).toBeLessThanOrEqual(
      snapshot.totalLiquidity
    );
    expect(snapshot.utilizationRate).toBeGreaterThanOrEqual(0);
    expect(snapshot.utilizationRate).toBeLessThanOrEqual(1);
    expect(snapshot.currentYield).toBeGreaterThan(0);
    expect(snapshot.volatility).toBeGreaterThanOrEqual(0);
  });

  it("strategy affects estimated yield", async () => {
    const conservative = await adapter.quoteReserveDeployment({
      poolId: "P1",
      notional: 10000,
      strategy: "conservative",
    });
    const aggressive = await adapter.quoteReserveDeployment({
      poolId: "P1",
      notional: 10000,
      strategy: "aggressive",
    });

    expect(aggressive.estimatedYield).toBeGreaterThan(
      conservative.estimatedYield
    );
  });
});

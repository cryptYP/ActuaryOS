import { describe, it, expect, beforeEach } from "vitest";
import { MockXrplAdapter } from "../xrpl/mock";

describe("XrplAdapter conformance (MockXrplAdapter)", () => {
  let adapter: MockXrplAdapter;

  beforeEach(() => {
    adapter = new MockXrplAdapter();
  });

  it("can connect and disconnect", async () => {
    expect(adapter.isConnected()).toBe(false);
    await adapter.connect();
    expect(adapter.isConnected()).toBe(true);
    await adapter.disconnect();
    expect(adapter.isConnected()).toBe(false);
  });

  it("getNetwork returns valid network string", () => {
    expect(adapter.getNetwork()).toBe("testnet");
  });

  it("can create payment intent and get it back", async () => {
    const result = await adapter.createPaymentIntent({
      toAddress: "rTestDestinationXXXXXXXXXXXXXXXXX",
      amount: 100,
      currency: "XRP",
      issuer: null,
      memo: null,
    });

    expect(result.txHash).toMatch(/^MOCK_TX_/);
    expect(result.toAddress).toBe("rTestDestinationXXXXXXXXXXXXXXXXX");
    expect(result.amount).toBe(100);
    expect(result.currency).toBe("XRP");
    expect(result.status).toBe("pending");
    expect(result.explorerUrl).toContain("testnet.xrpl.org");
  });

  it("sendPayment returns valid XrplPaymentResult", async () => {
    const result = await adapter.sendPayment({
      toAddress: "rTestDestinationXXXXXXXXXXXXXXXXX",
      amount: 250,
      currency: "RLUSD",
      issuer: "rIssuerXXXXXXXXXXXXXXXXXXXXXXXXXX",
      memo: "Test payment",
    });

    expect(result.txHash).toMatch(/^MOCK_TX_/);
    expect(result.fromAddress).toBeTruthy();
    expect(result.toAddress).toBe("rTestDestinationXXXXXXXXXXXXXXXXX");
    expect(result.amount).toBe(250);
    expect(result.currency).toBe("RLUSD");
    expect(result.issuer).toBe("rIssuerXXXXXXXXXXXXXXXXXXXXXXXXXX");
    expect(result.status).toBe("tesSUCCESS");
    expect(result.ledgerIndex).toBeGreaterThan(0);
    expect(result.explorerUrl).toContain(result.txHash);
  });

  it("executePayout returns valid XrplPayoutResult", async () => {
    const intent = await adapter.createPayoutIntent({
      claimId: "CLAIM_001",
      toAddress: "rPayoutDestXXXXXXXXXXXXXXXXXXXXXX",
      amount: 500,
      currency: "XRP",
    });

    expect(intent.payoutIntentId).toContain("CLAIM_001");
    expect(intent.status).toBe("pending");

    const result = await adapter.executePayout(intent.payoutIntentId);

    expect(result.payoutIntentId).toBe(intent.payoutIntentId);
    expect(result.txHash).toMatch(/^MOCK_TX_/);
    expect(result.status).toBe("tesSUCCESS");
    expect(result.ledgerIndex).toBeGreaterThan(0);
    expect(result.explorerUrl).toContain(result.txHash);
  });

  it("executePayout throws for unknown intent", async () => {
    await expect(adapter.executePayout("NONEXISTENT")).rejects.toThrow(
      "Payout intent not found"
    );
  });

  it("getTransactionStatus returns valid TxStatus", async () => {
    const status = await adapter.getTransactionStatus("MOCK_TX_000001");

    expect(status.txHash).toBe("MOCK_TX_000001");
    expect(status.status).toBe("tesSUCCESS");
    expect(status.ledgerIndex).toBeGreaterThan(0);
    expect(status.finalizedAt).toBeInstanceOf(Date);
  });

  it("getAccountInfo returns realistic data", async () => {
    const info = await adapter.getAccountInfo("rTestAddressXXXXXXXXX");

    expect(info.address).toBe("rTestAddressXXXXXXXXX");
    expect(info.balance).toBe(10000);
    expect(info.currency).toBe("XRP");
    expect(info.sequence).toBeGreaterThan(0);
    expect(info.ownerCount).toBeGreaterThanOrEqual(0);
  });

  it("getAccountTransactions returns array of transactions", async () => {
    const txs = await adapter.getAccountTransactions("rTestAddressXXXX", 5);

    expect(Array.isArray(txs)).toBe(true);
    expect(txs.length).toBeGreaterThan(0);
    expect(txs.length).toBeLessThanOrEqual(5);

    const first = txs[0]!;
    expect(first.txHash).toBeTruthy();
    expect(first.type).toBe("Payment");
    expect(first.amount).toBeGreaterThan(0);
    expect(first.timestamp).toBeInstanceOf(Date);
  });

  it("createEscrow returns valid escrow result", async () => {
    const result = await adapter.createEscrow({
      toAddress: "rEscrowDestXXXXXXXXXXXXXXXXXXXXXX",
      amount: 1000,
      currency: "XRP",
      condition:
        "A0258020E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855810100",
      cancelAfterUnixSeconds: Math.floor(Date.now() / 1000) + 86400,
    });

    expect(result.escrowId).toMatch(/^ESCROW_/);
    expect(result.txHash).toMatch(/^MOCK_TX_/);
    expect(result.status).toBe("tesSUCCESS");
  });

  it("releaseEscrow returns valid result", async () => {
    const escrow = await adapter.createEscrow({
      toAddress: "rEscrowDestXXXXXXXXXXXXXXXXXXXXXX",
      amount: 500,
      currency: "XRP",
      condition: "COND_ABC",
      cancelAfterUnixSeconds: Math.floor(Date.now() / 1000) + 86400,
    });

    const release = await adapter.releaseEscrow({
      escrowId: escrow.escrowId,
      fulfillment: "FULFILL_ABC",
    });

    expect(release.txHash).toMatch(/^MOCK_TX_/);
    expect(release.status).toBe("tesSUCCESS");
    expect(release.releasedAmount).toBeGreaterThanOrEqual(0);
  });

  it("generates unique tx hashes", async () => {
    const r1 = await adapter.sendPayment({
      toAddress: "rAddr1",
      amount: 10,
      currency: "XRP",
      issuer: null,
      memo: null,
    });
    const r2 = await adapter.sendPayment({
      toAddress: "rAddr2",
      amount: 20,
      currency: "XRP",
      issuer: null,
      memo: null,
    });

    expect(r1.txHash).not.toBe(r2.txHash);
  });
});

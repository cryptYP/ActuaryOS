import type {
  XrplAdapter,
  XrplPaymentParams,
  XrplPaymentResult,
  XrplPayoutParams,
  XrplPayoutResult,
  XrplEscrowParams,
  XrplEscrowResult,
  XrplEscrowReleaseParams,
  XrplEscrowReleaseResult,
  XrplTransactionStatus,
  XrplAccountInfo,
  XrplAccountTransaction,
} from "@actuaryos/types";

export class MockXrplAdapter implements XrplAdapter {
  private connected = false;
  private txCounter = 0;
  private paymentIntents = new Map<string, XrplPaymentResult>();
  private payoutIntents = new Map<string, XrplPayoutResult>();
  private escrows = new Map<string, XrplEscrowResult>();

  private nextTxHash(): string {
    this.txCounter += 1;
    return `MOCK_TX_${String(this.txCounter).padStart(6, "0")}`;
  }

  private nextLedgerIndex(): number {
    return 80_000_000 + this.txCounter;
  }

  async connect(): Promise<void> {
    this.connected = true;
  }

  async disconnect(): Promise<void> {
    this.connected = false;
  }

  isConnected(): boolean {
    return this.connected;
  }

  getNetwork(): string {
    return "testnet";
  }

  async createPaymentIntent(
    params: XrplPaymentParams
  ): Promise<XrplPaymentResult> {
    const txHash = this.nextTxHash();
    const result: XrplPaymentResult = {
      txHash,
      ledgerIndex: this.nextLedgerIndex(),
      fromAddress: "rMockSenderXXXXXXXXXXXXXXXXXXXXXXX",
      toAddress: params.toAddress,
      amount: params.amount,
      currency: params.currency,
      issuer: params.issuer,
      status: "pending",
      explorerUrl: `https://testnet.xrpl.org/transactions/${txHash}`,
    };
    this.paymentIntents.set(txHash, result);
    return result;
  }

  async sendPayment(params: XrplPaymentParams): Promise<XrplPaymentResult> {
    const txHash = this.nextTxHash();
    const result: XrplPaymentResult = {
      txHash,
      ledgerIndex: this.nextLedgerIndex(),
      fromAddress: "rMockSenderXXXXXXXXXXXXXXXXXXXXXXX",
      toAddress: params.toAddress,
      amount: params.amount,
      currency: params.currency,
      issuer: params.issuer,
      status: "tesSUCCESS",
      explorerUrl: `https://testnet.xrpl.org/transactions/${txHash}`,
    };
    this.paymentIntents.set(txHash, result);
    return result;
  }

  async createPayoutIntent(
    params: XrplPayoutParams
  ): Promise<XrplPayoutResult> {
    const txHash = this.nextTxHash();
    const payoutIntentId = `PAYOUT_${params.claimId}_${this.txCounter}`;
    const result: XrplPayoutResult = {
      payoutIntentId,
      txHash,
      ledgerIndex: this.nextLedgerIndex(),
      status: "pending",
      explorerUrl: `https://testnet.xrpl.org/transactions/${txHash}`,
    };
    this.payoutIntents.set(payoutIntentId, result);
    return result;
  }

  async executePayout(payoutIntentId: string): Promise<XrplPayoutResult> {
    const intent = this.payoutIntents.get(payoutIntentId);
    if (!intent) {
      throw new Error(`Payout intent not found: ${payoutIntentId}`);
    }
    const txHash = this.nextTxHash();
    const result: XrplPayoutResult = {
      ...intent,
      txHash,
      ledgerIndex: this.nextLedgerIndex(),
      status: "tesSUCCESS",
      explorerUrl: `https://testnet.xrpl.org/transactions/${txHash}`,
    };
    this.payoutIntents.set(payoutIntentId, result);
    return result;
  }

  async createEscrow(params: XrplEscrowParams): Promise<XrplEscrowResult> {
    const txHash = this.nextTxHash();
    const escrowId = `ESCROW_${this.txCounter}`;
    const result: XrplEscrowResult = {
      escrowId,
      txHash,
      ledgerIndex: this.nextLedgerIndex(),
      status: "tesSUCCESS",
    };
    this.escrows.set(escrowId, result);
    return result;
  }

  async releaseEscrow(
    params: XrplEscrowReleaseParams
  ): Promise<XrplEscrowReleaseResult> {
    const escrow = this.escrows.get(params.escrowId);
    if (!escrow) {
      throw new Error(`Escrow not found: ${params.escrowId}`);
    }
    const txHash = this.nextTxHash();
    return {
      txHash,
      ledgerIndex: this.nextLedgerIndex(),
      status: "tesSUCCESS",
      releasedAmount: 1000,
    };
  }

  async getTransactionStatus(
    txHash: string
  ): Promise<XrplTransactionStatus> {
    return {
      txHash,
      status: "tesSUCCESS",
      ledgerIndex: 80_000_001,
      finalizedAt: new Date("2026-01-15T12:00:00Z"),
    };
  }

  async getAccountInfo(address: string): Promise<XrplAccountInfo> {
    return {
      address,
      balance: 10000,
      currency: "XRP",
      sequence: 12345,
      ownerCount: 3,
    };
  }

  async getAccountTransactions(
    address: string,
    limit = 10
  ): Promise<XrplAccountTransaction[]> {
    const txs: XrplAccountTransaction[] = [];
    for (let i = 0; i < Math.min(limit, 3); i++) {
      txs.push({
        txHash: `MOCK_HIST_TX_${i}`,
        type: "Payment",
        amount: 100 + i * 50,
        currency: "XRP",
        counterparty: "rMockCounterpartyXXXXXXXXXXXXXXXX",
        timestamp: new Date(`2026-01-${15 - i}T12:00:00Z`),
        ledgerIndex: 80_000_000 - i,
      });
    }
    return txs;
  }
}

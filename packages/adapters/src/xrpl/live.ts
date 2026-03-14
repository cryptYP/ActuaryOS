import { Client, Wallet, xrpToDrops, dropsToXrp } from "xrpl";
import type { Payment, EscrowCreate } from "xrpl";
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

export interface XrplLiveConfig {
  wssUrl: string;
  network: "testnet" | "devnet" | "mainnet";
  walletSeed: string;
  rlusdIssuer?: string;
}

export class XrplAdapterError extends Error {
  public readonly code: string;
  public readonly details: unknown;

  constructor(message: string, code: string, details?: unknown) {
    super(message);
    this.name = "XrplAdapterError";
    this.code = code;
    this.details = details;
  }
}

export class XrplLiveAdapter implements XrplAdapter {
  private client: Client;
  private wallet: Wallet;
  private config: XrplLiveConfig;
  private connected = false;
  private paymentIntents = new Map<string, XrplPaymentResult>();
  private payoutIntents = new Map<string, XrplPayoutResult & { params: XrplPayoutParams }>();
  private escrowCounter = 0;

  constructor(config: XrplLiveConfig) {
    this.config = config;
    this.client = new Client(config.wssUrl);
    this.wallet = Wallet.fromSeed(config.walletSeed);
  }

  async connect(): Promise<void> {
    if (!this.connected) {
      try {
        await this.client.connect();
        this.connected = true;
      } catch (err) {
        throw new XrplAdapterError(
          "Failed to connect to XRPL",
          "CONNECTION_FAILED",
          err
        );
      }
    }
  }

  async disconnect(): Promise<void> {
    if (this.connected) {
      try {
        await this.client.disconnect();
        this.connected = false;
      } catch (err) {
        throw new XrplAdapterError(
          "Failed to disconnect from XRPL",
          "DISCONNECT_FAILED",
          err
        );
      }
    }
  }

  isConnected(): boolean {
    return this.connected;
  }

  getNetwork(): string {
    return this.config.network;
  }

  private explorerUrl(txHash: string): string {
    return `https://testnet.xrpl.org/transactions/${txHash}`;
  }

  private async ensureConnected(): Promise<void> {
    if (!this.connected) {
      await this.connect();
    }
  }

  private buildAmount(
    amount: number,
    currency: string,
    issuer: string | null
  ): Payment["Amount"] {
    if (currency === "XRP") {
      return xrpToDrops(amount);
    }
    return {
      currency,
      value: String(amount),
      issuer: issuer ?? this.config.rlusdIssuer ?? "",
    };
  }

  async createPaymentIntent(
    params: XrplPaymentParams
  ): Promise<XrplPaymentResult> {
    const intentId = `INTENT_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    const result: XrplPaymentResult = {
      txHash: intentId,
      ledgerIndex: 0,
      fromAddress: this.wallet.address,
      toAddress: params.toAddress,
      amount: params.amount,
      currency: params.currency,
      issuer: params.issuer,
      status: "pending",
      explorerUrl: "",
    };
    this.paymentIntents.set(intentId, result);
    return result;
  }

  async sendPayment(params: XrplPaymentParams): Promise<XrplPaymentResult> {
    await this.ensureConnected();

    try {
      const payment: Payment = {
        TransactionType: "Payment",
        Account: this.wallet.address,
        Destination: params.toAddress,
        Amount: this.buildAmount(params.amount, params.currency, params.issuer),
      };

      if (params.memo) {
        payment.Memos = [
          {
            Memo: {
              MemoType: Buffer.from("text/plain", "utf8").toString("hex"),
              MemoData: Buffer.from(params.memo, "utf8").toString("hex"),
            },
          },
        ];
      }

      const prepared = await this.client.autofill(payment);
      const signed = this.wallet.sign(prepared);
      const response = await this.client.submitAndWait(signed.tx_blob);

      const txHash = signed.hash;
      const meta = response.result.meta;
      const ledgerIndex =
        typeof response.result.ledger_index === "number"
          ? response.result.ledger_index
          : 0;

      const engineResult =
        typeof meta === "object" && meta !== null && "TransactionResult" in meta
          ? (meta as { TransactionResult: string }).TransactionResult
          : "unknown";

      const result: XrplPaymentResult = {
        txHash,
        ledgerIndex,
        fromAddress: this.wallet.address,
        toAddress: params.toAddress,
        amount: params.amount,
        currency: params.currency,
        issuer: params.issuer,
        status: engineResult,
        explorerUrl: this.explorerUrl(txHash),
      };

      this.paymentIntents.set(txHash, result);
      return result;
    } catch (err) {
      throw new XrplAdapterError(
        `Payment failed: ${err instanceof Error ? err.message : String(err)}`,
        "PAYMENT_FAILED",
        err
      );
    }
  }

  async createPayoutIntent(
    params: XrplPayoutParams
  ): Promise<XrplPayoutResult> {
    const payoutIntentId = `PAYOUT_${params.claimId}_${Date.now()}`;
    const result: XrplPayoutResult = {
      payoutIntentId,
      txHash: "",
      ledgerIndex: 0,
      status: "pending",
      explorerUrl: "",
    };
    this.payoutIntents.set(payoutIntentId, { ...result, params });
    return result;
  }

  async executePayout(payoutIntentId: string): Promise<XrplPayoutResult> {
    const intent = this.payoutIntents.get(payoutIntentId);
    if (!intent) {
      throw new XrplAdapterError(
        `Payout intent not found: ${payoutIntentId}`,
        "PAYOUT_NOT_FOUND"
      );
    }

    const { params } = intent;
    const paymentResult = await this.sendPayment({
      toAddress: params.toAddress,
      amount: params.amount,
      currency: params.currency,
      issuer: null,
      memo: `Claim payout: ${params.claimId}`,
    });

    const result: XrplPayoutResult = {
      payoutIntentId,
      txHash: paymentResult.txHash,
      ledgerIndex: paymentResult.ledgerIndex,
      status: paymentResult.status,
      explorerUrl: paymentResult.explorerUrl,
    };

    this.payoutIntents.set(payoutIntentId, { ...result, params });
    return result;
  }

  async createEscrow(params: XrplEscrowParams): Promise<XrplEscrowResult> {
    await this.ensureConnected();

    try {
      const escrowCreate: EscrowCreate = {
        TransactionType: "EscrowCreate",
        Account: this.wallet.address,
        Destination: params.toAddress,
        Amount: xrpToDrops(params.amount),
        Condition: params.condition,
        CancelAfter: params.cancelAfterUnixSeconds,
      };

      const prepared = await this.client.autofill(escrowCreate);
      const signed = this.wallet.sign(prepared);
      const response = await this.client.submitAndWait(signed.tx_blob);

      const txHash = signed.hash;
      const ledgerIndex =
        typeof response.result.ledger_index === "number"
          ? response.result.ledger_index
          : 0;

      const meta = response.result.meta;
      const engineResult =
        typeof meta === "object" && meta !== null && "TransactionResult" in meta
          ? (meta as { TransactionResult: string }).TransactionResult
          : "unknown";

      this.escrowCounter += 1;
      const escrowId = `ESCROW_${this.escrowCounter}_${txHash.slice(0, 8)}`;

      return {
        escrowId,
        txHash,
        ledgerIndex,
        status: engineResult,
      };
    } catch (err) {
      throw new XrplAdapterError(
        `Escrow creation failed: ${err instanceof Error ? err.message : String(err)}`,
        "ESCROW_FAILED",
        err
      );
    }
  }

  async releaseEscrow(
    params: XrplEscrowReleaseParams
  ): Promise<XrplEscrowReleaseResult> {
    await this.ensureConnected();

    try {
      // EscrowFinish requires owner + sequence; simplified here
      const escrowFinish = {
        TransactionType: "EscrowFinish" as const,
        Account: this.wallet.address,
        Owner: this.wallet.address,
        OfferSequence: 0, // Would need to be tracked from creation
        Condition: "",
        Fulfillment: params.fulfillment,
      };

      const prepared = await this.client.autofill(escrowFinish);
      const signed = this.wallet.sign(prepared);
      const response = await this.client.submitAndWait(signed.tx_blob);

      const txHash = signed.hash;
      const ledgerIndex =
        typeof response.result.ledger_index === "number"
          ? response.result.ledger_index
          : 0;

      const meta = response.result.meta;
      const engineResult =
        typeof meta === "object" && meta !== null && "TransactionResult" in meta
          ? (meta as { TransactionResult: string }).TransactionResult
          : "unknown";

      return {
        txHash,
        ledgerIndex,
        status: engineResult,
        releasedAmount: 0, // Would parse from metadata
      };
    } catch (err) {
      throw new XrplAdapterError(
        `Escrow release failed: ${err instanceof Error ? err.message : String(err)}`,
        "ESCROW_RELEASE_FAILED",
        err
      );
    }
  }

  async getTransactionStatus(
    txHash: string
  ): Promise<XrplTransactionStatus> {
    await this.ensureConnected();

    try {
      const response = await this.client.request({
        command: "tx",
        transaction: txHash,
      });

      const meta = response.result.meta;
      const engineResult =
        typeof meta === "object" && meta !== null && "TransactionResult" in meta
          ? (meta as { TransactionResult: string }).TransactionResult
          : "unknown";

      const ledgerIndex =
        typeof response.result.ledger_index === "number"
          ? response.result.ledger_index
          : 0;

      const dateField = (response.result as Record<string, unknown>)["date"];
      const finalizedAt =
        typeof dateField === "number"
          ? new Date((dateField + 946684800) * 1000) // Ripple epoch offset
          : null;

      return {
        txHash,
        status: engineResult,
        ledgerIndex,
        finalizedAt,
      };
    } catch (err) {
      throw new XrplAdapterError(
        `Transaction status lookup failed: ${err instanceof Error ? err.message : String(err)}`,
        "TX_STATUS_FAILED",
        err
      );
    }
  }

  async getAccountInfo(address: string): Promise<XrplAccountInfo> {
    await this.ensureConnected();

    try {
      const response = await this.client.request({
        command: "account_info",
        account: address,
        ledger_index: "validated",
      });

      const accountData = response.result.account_data;

      return {
        address: accountData.Account,
        balance: Number(dropsToXrp(accountData.Balance as string)),
        currency: "XRP",
        sequence: accountData.Sequence,
        ownerCount: accountData.OwnerCount,
      };
    } catch (err) {
      throw new XrplAdapterError(
        `Account info lookup failed: ${err instanceof Error ? err.message : String(err)}`,
        "ACCOUNT_INFO_FAILED",
        err
      );
    }
  }

  async getAccountTransactions(
    address: string,
    limit = 20
  ): Promise<XrplAccountTransaction[]> {
    await this.ensureConnected();

    try {
      const response = await this.client.request({
        command: "account_tx",
        account: address,
        limit,
      });

      const transactions: XrplAccountTransaction[] = [];

      for (const entry of response.result.transactions) {
        const tx = entry.tx;
        if (!tx) continue;

        const txAny = tx as Record<string, unknown>;
        const meta = entry.meta as Record<string, unknown> | undefined;
        const dateField = txAny["date"];
        const timestamp =
          typeof dateField === "number"
            ? new Date((dateField + 946684800) * 1000)
            : new Date();

        let amount = 0;
        let currency = "XRP";
        const rawAmount = txAny["Amount"];
        if (typeof rawAmount === "string") {
          amount = Number(dropsToXrp(rawAmount));
        } else if (typeof rawAmount === "object" && rawAmount !== null) {
          const amountObj = rawAmount as { value?: string; currency?: string };
          amount = Number(amountObj.value ?? "0");
          currency = amountObj.currency ?? "XRP";
        }

        const counterparty =
          txAny["TransactionType"] === "Payment"
            ? String(txAny["Destination"] ?? "")
            : "";

        transactions.push({
          txHash: String(txAny["hash"] ?? ""),
          type: String(txAny["TransactionType"] ?? "unknown"),
          amount,
          currency,
          counterparty,
          timestamp,
          ledgerIndex:
            typeof txAny["ledger_index"] === "number"
              ? txAny["ledger_index"]
              : 0,
        });
      }

      return transactions;
    } catch (err) {
      throw new XrplAdapterError(
        `Account transactions lookup failed: ${err instanceof Error ? err.message : String(err)}`,
        "ACCOUNT_TX_FAILED",
        err
      );
    }
  }
}

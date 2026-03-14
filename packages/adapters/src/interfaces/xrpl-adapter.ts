export interface XrplPaymentParams {
  fromAddress: string;
  toAddress: string;
  amount: number;
  currency: string;
  memo?: string;
}

export interface XrplEscrowParams {
  fromAddress: string;
  toAddress: string;
  amount: number;
  currency: string;
  releaseCondition?: string;
}

export interface XrplTransactionResult {
  txHash: string;
  status: 'confirmed' | 'pending' | 'failed';
  fee: number;
  timestamp: Date;
}

export interface IXrplAdapter {
  connect(): Promise<void>;
  disconnect(): Promise<void>;
  isConnected(): boolean;
  getBalance(address: string): Promise<{ available: number; currency: string }>;
  sendPayment(params: XrplPaymentParams): Promise<XrplTransactionResult>;
  sendPayout(params: XrplPaymentParams): Promise<XrplTransactionResult>;
  createEscrow(params: XrplEscrowParams): Promise<XrplTransactionResult>;
}

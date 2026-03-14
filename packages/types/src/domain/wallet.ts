import { z } from 'zod';
import { WalletProviderType } from '../enums.js';

export const WalletConnectionSchema = z.object({
  id: z.string(),
  userId: z.string(),
  provider: z.nativeEnum(WalletProviderType),
  address: z.string(),
  isActive: z.boolean(),
  connectedAt: z.date(),
});

export type WalletConnection = z.infer<typeof WalletConnectionSchema>;

export const ChainTransactionSchema = z.object({
  id: z.string(),
  walletId: z.string().nullable(),
  txHash: z.string(),
  txType: z.string(),
  fromAddress: z.string(),
  toAddress: z.string(),
  amount: z.number(),
  currency: z.string(),
  network: z.string(),
  status: z.string(),
  confirmedAt: z.date().nullable(),
  createdAt: z.date(),
});

export type ChainTransaction = z.infer<typeof ChainTransactionSchema>;

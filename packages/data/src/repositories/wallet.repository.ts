import type { PrismaClient } from '@prisma/client';

export class WalletRepository {
  constructor(private prisma: PrismaClient) {}

  async createConnection(data: {
    id: string;
    userId: string;
    provider: string;
    address: string;
  }) {
    return this.prisma.walletConnection.create({ data: data as any });
  }

  async findByUserId(userId: string) {
    return this.prisma.walletConnection.findMany({
      where: { userId, isActive: true },
    });
  }

  async createChainTx(data: {
    id: string;
    walletId?: string;
    txHash: string;
    txType: string;
    fromAddress: string;
    toAddress: string;
    amount: number;
    currency: string;
    network: string;
    status: string;
    confirmedAt?: Date;
  }) {
    return this.prisma.chainTransaction.create({ data: data as any });
  }

  async findChainTxByHash(txHash: string) {
    return this.prisma.chainTransaction.findUnique({ where: { txHash } });
  }

  async updateChainTx(id: string, data: Record<string, unknown>) {
    return this.prisma.chainTransaction.update({ where: { id }, data: data as any });
  }
}

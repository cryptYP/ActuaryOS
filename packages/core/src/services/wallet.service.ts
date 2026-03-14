import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes } from '@actuaryos/types';

export class WalletService {
  constructor(private ctx: ServiceContext) {}

  async createSession(userId: string, provider: string, address: string) {
    const walletId = generateId(idPrefixes.wallet);

    const wallet = await this.ctx.repos.wallet.createConnection({
      id: walletId,
      userId,
      provider,
      address,
    });

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'WALLET_CONNECTED',
      entityType: 'WalletConnection',
      entityId: walletId,
      userId,
      metadata: { provider, address },
    });

    return wallet;
  }

  async getSession(userId: string) {
    return this.ctx.repos.wallet.findByUserId(userId);
  }
}

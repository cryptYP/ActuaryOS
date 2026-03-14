import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes } from '@actuaryos/types';

export class PoolService {
  constructor(private ctx: ServiceContext) {}

  async createPool(data: {
    orgId: string;
    name: string;
    description?: string;
    coverageType: string;
    maxCoverage: number;
    riskLoadPercent?: number;
    expenseLoadPercent?: number;
    bufferLoadPercent?: number;
  }, userId?: string) {
    const id = generateId(idPrefixes.pool);
    const pool = await this.ctx.repos.pool.create({ id, ...data });

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'POOL_CREATED',
      entityType: 'Pool',
      entityId: id,
      userId,
      metadata: { name: data.name, coverageType: data.coverageType },
    });

    return pool;
  }

  async getPool(id: string) {
    return this.ctx.repos.pool.findById(id);
  }

  async listPools(orgId?: string) {
    return this.ctx.repos.pool.findAll(orgId);
  }

  async updatePool(id: string, data: { name?: string; description?: string; status?: string; maxCoverage?: number }, userId?: string) {
    const pool = await this.ctx.repos.pool.update(id, data);

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'POOL_UPDATED',
      entityType: 'Pool',
      entityId: id,
      userId,
      metadata: data,
    });

    return pool;
  }

  async getPoolMetrics(poolId: string) {
    return this.ctx.repos.pool.getMetrics(poolId);
  }
}

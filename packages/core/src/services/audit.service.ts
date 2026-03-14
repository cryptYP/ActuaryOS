import type { ServiceContext } from '../context.js';

export class AuditService {
  constructor(private ctx: ServiceContext) {}

  async getAuditLog(options?: { limit?: number; offset?: number; action?: string }) {
    return this.ctx.repos.audit.findAll(options);
  }

  async getEntityAuditLog(entityType: string, entityId: string) {
    return this.ctx.repos.audit.findByEntity(entityType, entityId);
  }
}

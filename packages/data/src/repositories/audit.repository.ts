import type { PrismaClient } from '@prisma/client';

export class AuditRepository {
  constructor(private prisma: PrismaClient) {}

  async log(data: {
    id: string;
    action: string;
    entityType: string;
    entityId: string;
    userId?: string;
    metadata?: Record<string, unknown>;
  }) {
    return this.prisma.auditLog.create({ data: data as any });
  }

  async findByEntity(entityType: string, entityId: string) {
    return this.prisma.auditLog.findMany({
      where: { entityType, entityId },
      orderBy: { createdAt: 'desc' },
    });
  }

  async findAll(options?: { limit?: number; offset?: number; action?: string }) {
    return this.prisma.auditLog.findMany({
      where: options?.action ? { action: options.action as any } : undefined,
      orderBy: { createdAt: 'desc' },
      take: options?.limit ?? 100,
      skip: options?.offset ?? 0,
    });
  }
}

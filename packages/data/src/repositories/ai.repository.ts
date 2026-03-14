import type { PrismaClient } from '@prisma/client';

export class AiRepository {
  constructor(private prisma: PrismaClient) {}

  async createRun(data: {
    id: string;
    type: string;
    provider: string;
    model: string;
  }) {
    return this.prisma.aiRun.create({ data: data as any });
  }

  async findRunById(id: string) {
    return this.prisma.aiRun.findUnique({
      where: { id },
      include: { artifacts: true },
    });
  }

  async completeRun(id: string, data: {
    status: string;
    inputTokens?: number;
    outputTokens?: number;
    durationMs?: number;
    error?: string;
  }) {
    return this.prisma.aiRun.update({
      where: { id },
      data: { ...data, completedAt: new Date() } as any,
    });
  }

  async createArtifact(data: {
    id: string;
    aiRunId: string;
    artifactType: string;
    content: string;
    structuredData?: Record<string, unknown>;
  }) {
    return this.prisma.aiArtifact.create({ data: data as any });
  }
}

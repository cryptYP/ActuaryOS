import type { PrismaClient } from '@prisma/client';

export class UserRepository {
  constructor(private prisma: PrismaClient) {}

  async findById(id: string) {
    return this.prisma.user.findUnique({ where: { id } });
  }

  async findByEmail(email: string) {
    return this.prisma.user.findUnique({ where: { email } });
  }

  async createOrg(data: { id: string; name: string }) {
    return this.prisma.organization.create({ data });
  }

  async createUser(data: {
    id: string;
    orgId: string;
    email: string;
    name: string;
    role?: string;
  }) {
    return this.prisma.user.create({ data: data as any });
  }
}

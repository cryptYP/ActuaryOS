import { z } from 'zod';
import { AuditAction } from '../enums.js';

export const AuditLogSchema = z.object({
  id: z.string(),
  action: z.nativeEnum(AuditAction),
  entityType: z.string(),
  entityId: z.string(),
  userId: z.string().nullable(),
  metadata: z.record(z.unknown()).nullable(),
  createdAt: z.date(),
});

export type AuditLog = z.infer<typeof AuditLogSchema>;

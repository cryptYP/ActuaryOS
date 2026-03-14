import { z } from 'zod';

export const UserSchema = z.object({
  id: z.string(),
  orgId: z.string(),
  email: z.string().email(),
  name: z.string().min(1),
  role: z.enum(['admin', 'actuary', 'viewer']),
  createdAt: z.date(),
  updatedAt: z.date(),
});

export type User = z.infer<typeof UserSchema>;

export const OrganizationSchema = z.object({
  id: z.string(),
  name: z.string().min(1),
  createdAt: z.date(),
  updatedAt: z.date(),
});

export type Organization = z.infer<typeof OrganizationSchema>;

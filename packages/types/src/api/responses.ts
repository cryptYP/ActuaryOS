import { z } from 'zod';

export const ApiResponseSchema = <T extends z.ZodType>(dataSchema: T) =>
  z.object({
    success: z.boolean(),
    data: dataSchema.optional(),
    error: z.string().optional(),
    timestamp: z.string().datetime(),
  });

export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
  timestamp: string;
}

export function successResponse<T>(data: T): ApiResponse<T> {
  return {
    success: true,
    data,
    timestamp: new Date().toISOString(),
  };
}

export function errorResponse(error: string): ApiResponse<never> {
  return {
    success: false,
    error,
    timestamp: new Date().toISOString(),
  };
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface DashboardSummary {
  pool: {
    id: string;
    name: string;
    status: string;
    coverageType: string;
  };
  reserves: {
    totalDeposits: number;
    lockedAmount: number;
    availableAmount: number;
    sufficiencyRatio: number;
  };
  policies: {
    activeCount: number;
    totalPremiums: number;
    totalCoverage: number;
  };
  claims: {
    totalCount: number;
    pendingCount: number;
    approvedCount: number;
    totalPaid: number;
    lossRatio: number;
  };
  solvency: {
    buffer: number;
    ratio: number;
    scenario: string;
  };
}

export interface HealthResponse {
  status: 'ok' | 'degraded';
  version: string;
  timestamp: string;
  services: {
    database: boolean;
    redis: boolean;
  };
}

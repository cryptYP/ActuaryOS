// ---------------------------------------------------------------------------
// Adapter interfaces — ports for external systems
// ---------------------------------------------------------------------------

import type { CoverageType, ExecutionStatus } from "./enums";

// ---------------------------------------------------------------------------
// XRPL Adapter
// ---------------------------------------------------------------------------

export interface XrplPaymentParams {
  toAddress: string;
  amount: number;
  currency: string;
  issuer: string | null;
  memo: string | null;
}

export interface XrplPaymentResult {
  txHash: string;
  ledgerIndex: number;
  fromAddress: string;
  toAddress: string;
  amount: number;
  currency: string;
  issuer: string | null;
  status: string;
  explorerUrl: string;
}

export interface XrplPayoutParams {
  claimId: string;
  toAddress: string;
  amount: number;
  currency: string;
}

export interface XrplPayoutResult {
  payoutIntentId: string;
  txHash: string;
  ledgerIndex: number;
  status: string;
  explorerUrl: string;
}

export interface XrplEscrowParams {
  toAddress: string;
  amount: number;
  currency: string;
  condition: string;
  cancelAfterUnixSeconds: number;
}

export interface XrplEscrowResult {
  escrowId: string;
  txHash: string;
  ledgerIndex: number;
  status: string;
}

export interface XrplEscrowReleaseParams {
  escrowId: string;
  fulfillment: string;
}

export interface XrplEscrowReleaseResult {
  txHash: string;
  ledgerIndex: number;
  status: string;
  releasedAmount: number;
}

export interface XrplTransactionStatus {
  txHash: string;
  status: string;
  ledgerIndex: number;
  finalizedAt: Date | null;
}

export interface XrplAccountInfo {
  address: string;
  balance: number;
  currency: string;
  sequence: number;
  ownerCount: number;
}

export interface XrplAccountTransaction {
  txHash: string;
  type: string;
  amount: number;
  currency: string;
  counterparty: string;
  timestamp: Date;
  ledgerIndex: number;
}

export interface XrplAdapter {
  createPaymentIntent(params: XrplPaymentParams): Promise<XrplPaymentResult>;
  sendPayment(params: XrplPaymentParams): Promise<XrplPaymentResult>;
  createPayoutIntent(params: XrplPayoutParams): Promise<XrplPayoutResult>;
  executePayout(payoutIntentId: string): Promise<XrplPayoutResult>;
  createEscrow(params: XrplEscrowParams): Promise<XrplEscrowResult>;
  releaseEscrow(
    params: XrplEscrowReleaseParams
  ): Promise<XrplEscrowReleaseResult>;
  getTransactionStatus(txHash: string): Promise<XrplTransactionStatus>;
  getAccountInfo(address: string): Promise<XrplAccountInfo>;
  getAccountTransactions(
    address: string,
    limit?: number
  ): Promise<XrplAccountTransaction[]>;
  connect(): Promise<void>;
  disconnect(): Promise<void>;
  isConnected(): boolean;
  getNetwork(): string;
}

// ---------------------------------------------------------------------------
// Liquid Adapter (reserve management / yield)
// ---------------------------------------------------------------------------

export interface LiquidDeploymentQuoteParams {
  poolId: string;
  notional: number;
  strategy: string;
}

export interface LiquidDeploymentQuote {
  quoteId: string;
  notional: number;
  estimatedCost: number;
  estimatedSlippage: number;
  estimatedYield: number;
  liquidityWarning: string;
  expiresAt: Date;
}

export interface LiquidDeploymentResult {
  executionId: string;
  executedNotional: number;
  actualCost: number;
  actualSlippage: number;
  status: ExecutionStatus;
  txHash: string;
}

export interface LiquidUnwindQuoteParams {
  poolId: string;
  notional: number;
}

export interface LiquidUnwindQuote {
  quoteId: string;
  notional: number;
  estimatedProceeds: number;
  estimatedSlippage: number;
  liquidityWarning: string;
  expiresAt: Date;
}

export interface LiquidUnwindResult {
  executionId: string;
  executedNotional: number;
  actualProceeds: number;
  actualSlippage: number;
  status: ExecutionStatus;
  txHash: string;
}

export interface LiquidExecutionStatus {
  executionId: string;
  status: ExecutionStatus;
  executedNotional: number;
  txHash: string | null;
  completedAt: Date | null;
}

export interface LiquidMarketSnapshot {
  timestamp: Date;
  totalLiquidity: number;
  availableLiquidity: number;
  utilizationRate: number;
  currentYield: number;
  volatility: number;
}

export interface LiquidAdapter {
  quoteReserveDeployment(
    params: LiquidDeploymentQuoteParams
  ): Promise<LiquidDeploymentQuote>;
  executeReserveDeployment(quoteId: string): Promise<LiquidDeploymentResult>;
  quoteReserveUnwind(
    params: LiquidUnwindQuoteParams
  ): Promise<LiquidUnwindQuote>;
  executeReserveUnwind(quoteId: string): Promise<LiquidUnwindResult>;
  getExecutionStatus(executionId: string): Promise<LiquidExecutionStatus>;
  getMarketSnapshot(): Promise<LiquidMarketSnapshot>;
}

// ---------------------------------------------------------------------------
// Flight Data Adapter
// ---------------------------------------------------------------------------

export interface FlightStatus {
  flightNumber: string;
  airline: string;
  origin: string;
  destination: string;
  scheduledDeparture: Date;
  actualDeparture: Date | null;
  delayMinutes: number;
  status: "scheduled" | "departed" | "arrived" | "cancelled" | "diverted";
  source: string;
}

export interface HistoricalDelayRate {
  flightNumber: string;
  airline: string;
  origin: string;
  destination: string;
  sampleSize: number;
  averageDelayMinutes: number;
  medianDelayMinutes: number;
  p90DelayMinutes: number;
  p95DelayMinutes: number;
  cancellationRate: number;
  delayProbability: number;
  byMonth: Record<
    string,
    { averageDelay: number; sampleSize: number; delayProbability: number }
  >;
}

export interface WeatherRisk {
  airport: string;
  date: string;
  riskScore: number;
  factors: string[];
  forecastSummary: string;
  source: string;
}

export interface FlightDataAdapter {
  getFlightStatus(
    flightNumber: string,
    departureDate: string
  ): Promise<FlightStatus>;
  getHistoricalDelayRate(
    flightNumber: string,
    origin: string,
    destination: string,
    lookbackMonths?: number
  ): Promise<HistoricalDelayRate>;
  getWeatherRisk(airport: string, date: string): Promise<WeatherRisk>;
}

// ---------------------------------------------------------------------------
// AI Provider
// ---------------------------------------------------------------------------

export interface AiStructuredParams<T = unknown> {
  prompt: string;
  systemPrompt: string;
  schema: Record<string, unknown>;
  temperature?: number;
  maxTokens?: number;
  metadata?: Record<string, string>;
}

export interface AiStructuredResult<T = unknown> {
  data: T;
  tokensUsed: number;
  durationMs: number;
  model: string;
}

export interface AiTextParams {
  prompt: string;
  systemPrompt: string;
  temperature?: number;
  maxTokens?: number;
  metadata?: Record<string, string>;
}

export interface AiTextResult {
  text: string;
  tokensUsed: number;
  durationMs: number;
  model: string;
}

export interface AiMemoParams {
  context: Record<string, unknown>;
  memoType: string;
  systemPrompt: string;
  temperature?: number;
  maxTokens?: number;
}

export interface AiMemoResult {
  markdown: string;
  tokensUsed: number;
  durationMs: number;
  model: string;
}

export interface AIProvider {
  name: string;
  generateStructured<T = unknown>(
    params: AiStructuredParams<T>
  ): Promise<AiStructuredResult<T>>;
  generateText(params: AiTextParams): Promise<AiTextResult>;
  generateMemo(params: AiMemoParams): Promise<AiMemoResult>;
}

// ---------------------------------------------------------------------------
// Event Bus
// ---------------------------------------------------------------------------

import type { DomainEvent } from "./domain";
import type { DomainEventType } from "./enums";

export type EventHandler<TPayload = unknown> = (
  event: DomainEvent<TPayload>
) => void | Promise<void>;

export interface EventBus {
  emit<TPayload = unknown>(event: DomainEvent<TPayload>): Promise<void>;
  on<TPayload = unknown>(
    eventType: DomainEventType,
    handler: EventHandler<TPayload>
  ): void;
  off<TPayload = unknown>(
    eventType: DomainEventType,
    handler: EventHandler<TPayload>
  ): void;
}

// ---------------------------------------------------------------------------
// Adapter Registry
// ---------------------------------------------------------------------------

export interface AdapterRegistry {
  xrpl: XrplAdapter;
  liquid: LiquidAdapter;
  flightData: FlightDataAdapter;
  gemini: AIProvider;
  anthropic: AIProvider;
  eventBus: EventBus;
}

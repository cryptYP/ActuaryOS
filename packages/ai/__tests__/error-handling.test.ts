import { describe, it, expect } from 'vitest';
import { MockAiProvider } from '../src/providers/mock.js';
import { createAiOrchestrator } from '../src/orchestrator.js';
import { extractFlightFeatures } from '../src/services/extraction.js';
import { generateUnderwritingMemo } from '../src/services/underwriting-memo.js';
import { generateReserveMemo } from '../src/services/reserve-memo.js';
import { generateClaimsRationale } from '../src/services/claims-rationale.js';
import { generateScenarioNarrative } from '../src/services/scenario-narrative.js';

describe('MockAiProvider', () => {
  const provider = new MockAiProvider();

  it('returns underwriting content for underwriting prompts', async () => {
    const response = await provider.generateText({ prompt: 'underwriting analysis' });
    expect(response.content).toContain('Underwriting');
    expect(response.provider).toBe('mock');
    expect(response.durationMs).toBeGreaterThanOrEqual(0);
  });

  it('returns reserve content for reserve prompts', async () => {
    const response = await provider.generateText({ prompt: 'reserve analysis solvency' });
    expect(response.content).toContain('Reserve');
  });

  it('returns claims content for claims prompts', async () => {
    const response = await provider.generateText({ prompt: 'claims rationale decision' });
    expect(response.content).toContain('Claims');
  });

  it('returns scenario content for scenario prompts', async () => {
    const response = await provider.generateText({ prompt: 'stress scenario narrative' });
    expect(response.content).toContain('Scenario');
  });

  it('tracks token counts', async () => {
    const response = await provider.generateText({ prompt: 'test' });
    expect(response.inputTokens).toBeDefined();
    expect(response.outputTokens).toBeDefined();
  });

  it('generateStructured returns valid data', async () => {
    const { FlightDelayFeaturesSchema } = await import('@actuaryos/types');
    const response = await provider.generateStructured({
      prompt: 'extract flight data',
      schema: FlightDelayFeaturesSchema,
    });
    expect(response.data).toBeDefined();
    expect(response.data.airline).toBeTruthy();
    expect(response.data.flightNumber).toBeTruthy();
    expect(response.data.origin).toBeTruthy();
    expect(response.data.destination).toBeTruthy();
  });
});

describe('AI Orchestrator', () => {
  it('creates mock orchestrator when useRealAi is false', () => {
    const orchestrator = createAiOrchestrator(
      { useXrpl: false, useLiquid: false, useRealAi: false },
      '',
      '',
    );
    expect(orchestrator.reasoning.name).toBe('mock');
    expect(orchestrator.extraction.name).toBe('mock');
  });

  it('uses mock when real AI enabled but no keys', () => {
    const orchestrator = createAiOrchestrator(
      { useXrpl: false, useLiquid: false, useRealAi: true },
      '', // empty key
      '', // empty key
    );
    expect(orchestrator.reasoning.name).toBe('mock');
    expect(orchestrator.extraction.name).toBe('mock');
  });

  it('uses Anthropic when key provided and flag enabled', () => {
    const orchestrator = createAiOrchestrator(
      { useXrpl: false, useLiquid: false, useRealAi: true },
      'sk-ant-test-key',
      '',
    );
    expect(orchestrator.reasoning.name).toBe('anthropic');
    expect(orchestrator.extraction.name).toBe('mock');
  });

  it('uses Gemini when key provided and flag enabled', () => {
    const orchestrator = createAiOrchestrator(
      { useXrpl: false, useLiquid: false, useRealAi: true },
      '',
      'gemini-test-key',
    );
    expect(orchestrator.reasoning.name).toBe('mock');
    expect(orchestrator.extraction.name).toBe('gemini');
  });
});

describe('AI Services with Mock Provider', () => {
  const provider = new MockAiProvider();

  it('generateUnderwritingMemo returns memo', async () => {
    const result = await generateUnderwritingMemo(provider, {
      coverageType: 'FLIGHT_DELAY',
      inputData: { flightNumber: 'AA100' },
      features: { airline: 'AA', route: 'JFK-LAX' },
      probability: 0.22,
      premium: 152,
      expectedLoss: 110,
      concentrationScore: 0.05,
      reserveImpact: { currentSufficiency: 10.0, postPolicySufficiency: 9.5 },
    });
    expect(result.memo).toBeTruthy();
    expect(result.memo.length).toBeGreaterThan(50);
    expect(result.durationMs).toBeGreaterThanOrEqual(0);
  });

  it('generateReserveMemo returns memo', async () => {
    const result = await generateReserveMemo(provider, {
      poolName: 'Test Pool',
      reserves: { totalDeposits: 50000, locked: 5000, available: 45000, liabilities: 5000 },
      sufficiencyRatio: 9.0,
      activePolicies: 10,
      totalPremiums: 1500,
      stressResults: [
        { scenario: 'Normal', reserveAfter: 43000, breaches: false },
        { scenario: 'Severe', reserveAfter: -5000, breaches: true },
      ],
    });
    expect(result.memo).toBeTruthy();
    expect(result.durationMs).toBeGreaterThanOrEqual(0);
  });

  it('generateClaimsRationale returns rationale', async () => {
    const result = await generateClaimsRationale(provider, {
      triggerEvent: { flightNumber: 'AA100', delayMinutes: 90 },
      policy: { coverageType: 'FLIGHT_DELAY', coverageAmount: 500, policyData: { delayThresholdMinutes: 60 } },
      claimAmount: 500,
    });
    expect(result.rationale).toBeTruthy();
    expect(result.rationale.length).toBeGreaterThan(50);
  });

  it('generateScenarioNarrative returns narrative', async () => {
    const result = await generateScenarioNarrative(provider, {
      scenarioType: 'severe',
      multiplier: 5.0,
      projectedClaims: 15,
      projectedPayouts: 7500,
      reserveAfterStress: 42500,
    });
    expect(result.narrative).toBeTruthy();
  });

  it('extractFlightFeatures returns structured data', async () => {
    const result = await extractFlightFeatures(provider, {
      flightNumber: 'AA100',
      origin: 'JFK',
      destination: 'LAX',
    });
    expect(result.features.airline).toBe('AA');
    expect(result.features.route).toBe('JFK-LAX');
    expect(result.durationMs).toBeGreaterThanOrEqual(0);
  });
});

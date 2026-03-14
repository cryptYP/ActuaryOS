// ---------------------------------------------------------------------------
// UnderwritingService — pure orchestration of actuarial functions + AI
// Does NOT persist. Called by QuoteService.
// ---------------------------------------------------------------------------

import {
  assessFlightRisk,
  calculatePremium,
  assessReserveImpact,
  calculateConcentrationScore,
  assembleUnderwritingResult,
} from '@actuaryos/actuarial';
import { underwritingMemoPrompt, featureExtractionPrompt } from '@actuaryos/ai';
import type {
  UnderwritingResult,
  CoverageType,
  HistoricalDelayRate,
  WeatherRisk,
} from '@actuaryos/types';
import type { ServiceContext } from './context';

export interface UnderwritingInput {
  quoteId: string;
  poolId: string;
  coverageType: CoverageType;
  flightNumber: string;
  airline: string;
  origin: string;
  destination: string;
  departureDate: string;
  triggerThresholdMinutes: number;
  requestedPayout: number;
  currentAvailableReserves: number;
  currentLockedReserves: number;
  existingExpectedLiabilities: number;
  existingPolicies: Array<{
    route: string;
    airline: string;
    departureDate: string;
  }>;
}

export const UnderwritingService = {
  /**
   * Evaluate an insurance application through the full actuarial pipeline.
   * Returns UnderwritingResult without persisting anything.
   */
  async evaluateApplication(
    ctx: ServiceContext,
    input: UnderwritingInput,
  ): Promise<UnderwritingResult> {
    const route = `${input.origin}-${input.destination}`;

    // 1. Get flight data from adapter
    let historicalData: HistoricalDelayRate;
    let weatherRisk: WeatherRisk;
    try {
      [historicalData, weatherRisk] = await Promise.all([
        ctx.adapters.flightData.getHistoricalDelayRate(
          input.flightNumber,
          input.origin,
          input.destination,
        ),
        ctx.adapters.flightData.getWeatherRisk(input.origin, input.departureDate),
      ]);
    } catch (_e) {
      // Fallback to reasonable defaults when adapter unavailable
      historicalData = {
        flightNumber: input.flightNumber,
        airline: input.airline,
        origin: input.origin,
        destination: input.destination,
        sampleSize: 0,
        averageDelayMinutes: 15,
        medianDelayMinutes: 10,
        p90DelayMinutes: 45,
        p95DelayMinutes: 60,
        cancellationRate: 0.02,
        delayProbability: 0.15,
        byMonth: {},
      };
      weatherRisk = {
        airport: input.origin,
        date: input.departureDate,
        riskScore: 0.2,
        factors: ['default-estimate'],
        forecastSummary: 'No weather data available',
        source: 'fallback',
      };
    }

    // 2. Assess flight risk
    const flightRisk = assessFlightRisk({
      airline: input.airline,
      route,
      departureDate: input.departureDate,
      historicalDelayRate: historicalData.delayProbability,
      weatherRiskScore: weatherRisk.riskScore,
    });

    // 3. Calculate premium
    const premiumResult = calculatePremium({
      probabilityOfTrigger: flightRisk.probabilityOfDelay,
      expectedPayout: input.requestedPayout,
      riskLoadFactor: flightRisk.confidenceBand === 'low' ? 0.35 : flightRisk.confidenceBand === 'medium' ? 0.25 : 0.18,
      expenseRatio: 0.08,
      reserveDeficitContribution: 0,
    });

    // 4. Assess reserve impact
    const reserveImpact = assessReserveImpact({
      currentAvailableReserves: input.currentAvailableReserves,
      currentLockedReserves: input.currentLockedReserves,
      newPolicyExpectedLoss: premiumResult.expectedLoss,
      newPolicyPayout: input.requestedPayout,
      existingExpectedLiabilities: input.existingExpectedLiabilities,
    });

    // 5. Calculate concentration
    const concentrationResult = calculateConcentrationScore(
      input.existingPolicies.map((p) => ({
        route: p.route,
        airline: p.airline,
        departureDate: p.departureDate,
      })),
      { route, airline: input.airline, departureDate: input.departureDate },
    );

    // 6. Assemble underwriting result
    const result = assembleUnderwritingResult(
      {
        flightRisk,
        premiumResult,
        reserveImpact,
        concentrationResult,
        requestedPayout: input.requestedPayout,
        coverageType: input.coverageType,
      },
      input.quoteId,
    );

    return result;
  },
};

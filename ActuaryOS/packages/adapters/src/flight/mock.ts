import type {
  FlightDataAdapter,
  FlightStatus,
  HistoricalDelayRate,
  WeatherRisk,
} from "@actuaryos/types";

interface AirlineFixture {
  airline: string;
  delayMinutes: number;
  status: FlightStatus["status"];
  origin: string;
  destination: string;
}

const AIRLINE_FIXTURES: Record<string, AirlineFixture> = {
  UA: {
    airline: "United Airlines",
    delayMinutes: 45,
    status: "departed",
    origin: "SFO",
    destination: "JFK",
  },
  DL: {
    airline: "Delta Air Lines",
    delayMinutes: 0,
    status: "departed",
    origin: "ATL",
    destination: "LAX",
  },
  AA: {
    airline: "American Airlines",
    delayMinutes: 120,
    status: "departed",
    origin: "DFW",
    destination: "ORD",
  },
  SW: {
    airline: "Southwest Airlines",
    delayMinutes: 0,
    status: "cancelled",
    origin: "MDW",
    destination: "DEN",
  },
};

const DEFAULT_FIXTURE: AirlineFixture = {
  airline: "Unknown Airline",
  delayMinutes: 15,
  status: "departed",
  origin: "LAX",
  destination: "SFO",
};

interface DelayRateFixture {
  delayProbability: number;
  cancellationRate: number;
  averageDelayMinutes: number;
  medianDelayMinutes: number;
  p90DelayMinutes: number;
  p95DelayMinutes: number;
}

const DELAY_RATE_FIXTURES: Record<string, DelayRateFixture> = {
  UA: {
    delayProbability: 0.22,
    cancellationRate: 0.03,
    averageDelayMinutes: 32,
    medianDelayMinutes: 18,
    p90DelayMinutes: 75,
    p95DelayMinutes: 120,
  },
  DL: {
    delayProbability: 0.12,
    cancellationRate: 0.01,
    averageDelayMinutes: 15,
    medianDelayMinutes: 8,
    p90DelayMinutes: 45,
    p95DelayMinutes: 70,
  },
  AA: {
    delayProbability: 0.18,
    cancellationRate: 0.025,
    averageDelayMinutes: 28,
    medianDelayMinutes: 15,
    p90DelayMinutes: 65,
    p95DelayMinutes: 110,
  },
  SW: {
    delayProbability: 0.2,
    cancellationRate: 0.04,
    averageDelayMinutes: 25,
    medianDelayMinutes: 12,
    p90DelayMinutes: 60,
    p95DelayMinutes: 95,
  },
};

const DEFAULT_DELAY_RATE: DelayRateFixture = {
  delayProbability: 0.17,
  cancellationRate: 0.02,
  averageDelayMinutes: 22,
  medianDelayMinutes: 12,
  p90DelayMinutes: 55,
  p95DelayMinutes: 90,
};

const SEASONAL_FACTORS: Record<string, number> = {
  "0": 1.1,
  "1": 1.05,
  "2": 0.95,
  "3": 0.9,
  "4": 0.85,
  "5": 1.0,
  "6": 1.15,
  "7": 1.1,
  "8": 0.9,
  "9": 0.85,
  "10": 0.95,
  "11": 1.3,
};

function extractAirlineCode(flightNumber: string): string {
  const match = flightNumber.match(/^([A-Z]{2})/);
  return match ? match[1]! : "";
}

export class MockFlightDataAdapter implements FlightDataAdapter {
  async getFlightStatus(
    flightNumber: string,
    departureDate: string
  ): Promise<FlightStatus> {
    const code = extractAirlineCode(flightNumber);
    const fixture = AIRLINE_FIXTURES[code] ?? DEFAULT_FIXTURE;

    const scheduled = new Date(departureDate + "T08:00:00Z");
    const actualDeparture =
      fixture.status === "cancelled"
        ? null
        : new Date(scheduled.getTime() + fixture.delayMinutes * 60 * 1000);

    return {
      flightNumber,
      airline: fixture.airline,
      origin: fixture.origin,
      destination: fixture.destination,
      scheduledDeparture: scheduled,
      actualDeparture,
      delayMinutes: fixture.delayMinutes,
      status: fixture.status,
      source: "mock",
    };
  }

  async getHistoricalDelayRate(
    flightNumber: string,
    origin: string,
    destination: string,
    _lookbackMonths = 12
  ): Promise<HistoricalDelayRate> {
    const code = extractAirlineCode(flightNumber);
    const rates = DELAY_RATE_FIXTURES[code] ?? DEFAULT_DELAY_RATE;
    const airlineFixture = AIRLINE_FIXTURES[code] ?? DEFAULT_FIXTURE;

    const byMonth: HistoricalDelayRate["byMonth"] = {};
    for (let m = 0; m < 12; m++) {
      const factor = SEASONAL_FACTORS[String(m)] ?? 1.0;
      byMonth[String(m)] = {
        averageDelay: Math.round(rates.averageDelayMinutes * factor),
        sampleSize: Math.round(15000 / 12),
        delayProbability: Math.min(1, rates.delayProbability * factor),
      };
    }

    return {
      flightNumber,
      airline: airlineFixture.airline,
      origin,
      destination,
      sampleSize: 15000,
      averageDelayMinutes: rates.averageDelayMinutes,
      medianDelayMinutes: rates.medianDelayMinutes,
      p90DelayMinutes: rates.p90DelayMinutes,
      p95DelayMinutes: rates.p95DelayMinutes,
      cancellationRate: rates.cancellationRate,
      delayProbability: rates.delayProbability,
      byMonth,
    };
  }

  async getWeatherRisk(airport: string, date: string): Promise<WeatherRisk> {
    const month = new Date(date).getMonth();

    let riskScore: number;
    let factors: string[];
    let forecastSummary: string;

    // Winter months: Nov (11), Dec (0), Jan (1)
    if (month === 11 || month === 0 || month === 1) {
      riskScore = 0.4;
      factors = ["Winter weather", "De-icing delays"];
      forecastSummary =
        "Winter conditions expected. Potential for snow, ice, and reduced visibility.";
    }
    // Summer months: Jun (5), Jul (6), Aug (7)
    else if (month === 5 || month === 6 || month === 7) {
      riskScore = 0.3;
      factors = ["Thunderstorm season", "Heat restrictions"];
      forecastSummary =
        "Summer weather pattern. Afternoon thunderstorms possible with heat-related ground delays.";
    }
    // Shoulder months
    else {
      riskScore = 0.15;
      factors = ["Normal conditions"];
      forecastSummary =
        "Typical weather conditions expected with low impact on operations.";
    }

    return {
      airport,
      date,
      riskScore,
      factors,
      forecastSummary,
      source: "mock",
    };
  }
}

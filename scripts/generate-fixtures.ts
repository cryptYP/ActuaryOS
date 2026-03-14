/**
 * Generate random realistic policy/claim data for testing.
 * Usage: pnpm tsx scripts/generate-fixtures.ts
 */

const airlines = ['AA', 'UA', 'DL', 'WN', 'B6', 'AS', 'BA', 'LH'];
const airports = ['JFK', 'LAX', 'ORD', 'ATL', 'SFO', 'SEA', 'LHR', 'DFW', 'MIA', 'DEN'];
const seasons = ['winter', 'spring', 'summer', 'fall'];
const names = ['Alice', 'Bob', 'Charlie', 'Diana', 'Eve', 'Frank', 'Grace', 'Henry'];
const surnames = ['Smith', 'Johnson', 'Brown', 'Davis', 'Wilson', 'Taylor', 'Clark', 'Hall'];

function randomFrom<T>(arr: T[]): T {
  return arr[Math.floor(Math.random() * arr.length)];
}

function randomInt(min: number, max: number): number {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

function generatePolicyholder() {
  return {
    name: `${randomFrom(names)} ${randomFrom(surnames)}`,
    email: `${randomFrom(names).toLowerCase()}${randomInt(1, 999)}@example.com`,
    walletAddress: `rTest${Math.random().toString(36).slice(2, 10)}`,
  };
}

function generateFlightQuoteInput() {
  const origin = randomFrom(airports);
  let dest = randomFrom(airports);
  while (dest === origin) dest = randomFrom(airports);
  const airline = randomFrom(airlines);

  return {
    flightNumber: `${airline}${randomInt(100, 999)}`,
    origin,
    destination: dest,
    date: `2026-${String(randomInt(4, 8)).padStart(2, '0')}-${String(randomInt(1, 28)).padStart(2, '0')}`,
    airline,
    route: `${origin}-${dest}`,
    season: randomFrom(seasons),
  };
}

function generateTriggerEvent(flightNumber: string) {
  return {
    eventType: 'FLIGHT_DELAY',
    eventData: {
      flightNumber,
      delayMinutes: randomInt(30, 180),
    },
  };
}

// Generate fixtures
const count = parseInt(process.argv[2] ?? '10');
console.log(`Generating ${count} fixture sets...\n`);

const fixtures = {
  policyholders: Array.from({ length: count }, generatePolicyholder),
  quoteInputs: Array.from({ length: count }, generateFlightQuoteInput),
  triggers: Array.from({ length: count }, (_, i) => {
    const input = generateFlightQuoteInput();
    return generateTriggerEvent(input.flightNumber);
  }),
};

console.log(JSON.stringify(fixtures, null, 2));

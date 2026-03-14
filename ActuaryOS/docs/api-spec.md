# ActuaryOS API Specification

All endpoints are Next.js Route Handlers under `/api/`. Request bodies are validated with Zod schemas. Errors return structured JSON with `error` and optional `details` fields.

Base URL: `http://localhost:3000`

---

## Health

### `GET /api/health`

Returns system health and adapter status.

**Response** `200 OK`
```json
{
  "status": "ok",
  "timestamp": "2026-03-14T12:00:00.000Z",
  "adapters": {
    "xrpl": "mock",
    "liquid": "mock",
    "ai": "mock",
    "flight": "mock"
  }
}
```

---

## Pools

### `POST /api/pools`

Create a new insurance pool.

**Request Body**
```json
{
  "name": "Flight Delay Coverage Pool",
  "slug": "flight-delay-coverage",
  "coverageType": "flight_delay",
  "currency": "RLUSD",
  "reserveTargetRatio": 1.5,
  "reserveMinimum": 100000,
  "maxExposure": 500000,
  "payoutRulesJson": {
    "minDelayMinutes": 30,
    "maxPayoutPerPolicy": 2000
  },
  "underwritingConfigJson": {
    "maxProbabilityThreshold": 0.4,
    "minPremiumFloor": 5
  }
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| name | string | Yes | Display name for the pool |
| slug | string | Yes | URL-safe identifier, must be unique |
| coverageType | enum | Yes | `flight_delay`, `weather`, `shipping`, `event_cancellation`, `custom` |
| currency | string | Yes | Settlement currency (e.g., `RLUSD`) |
| reserveTargetRatio | number | Yes | Target reserve-to-liability ratio (>= 0) |
| reserveMinimum | number | Yes | Minimum reserve floor in currency units |
| maxExposure | number | Yes | Maximum total exposure across all active policies |
| payoutRulesJson | object | Yes | Payout tier rules (product-specific) |
| underwritingConfigJson | object | Yes | Underwriting configuration parameters |

**Response** `201 Created`
```json
{
  "id": "uuid",
  "orgId": "default-org",
  "name": "Flight Delay Coverage Pool",
  "slug": "flight-delay-coverage",
  "coverageType": "flight_delay",
  "currency": "RLUSD",
  "reserveTargetRatio": 1.5,
  "reserveMinimum": 100000,
  "maxExposure": 500000,
  "payoutRulesJson": {},
  "underwritingConfigJson": {},
  "status": "draft",
  "createdByUserId": "system",
  "createdAt": "2026-03-14T12:00:00.000Z",
  "updatedAt": "2026-03-14T12:00:00.000Z"
}
```

**Status Codes**
- `201` -- Pool created
- `400` -- Validation error (e.g., duplicate slug)

---

### `GET /api/pools`

List all pools, optionally filtered.

**Query Parameters**
| Param | Type | Description |
|-------|------|-------------|
| orgId | string | Filter by organization |
| status | string | Filter by status (`draft`, `active`, `paused`, `closed`) |

**Response** `200 OK`
```json
{
  "pools": [ /* Pool objects */ ],
  "total": 1
}
```

---

### `GET /api/pools/:id`

Get a single pool by ID.

**Response** `200 OK` -- Pool object

**Status Codes**
- `200` -- Pool found
- `404` -- Pool not found

---

### `PATCH /api/pools/:id`

Update pool status (lifecycle transition).

**Request Body**
```json
{
  "status": "active",
  "userId": "operator-user-id"
}
```

**Response** `200 OK` -- Updated pool object

**Status Codes**
- `200` -- Status updated
- `400` -- Invalid transition (e.g., `closed` -> `active`)
- `404` -- Pool not found

---

## Capital Deposits

### `POST /api/pools/:id/deposits`

Record a capital deposit into a pool's reserve account.

**Request Body**
```json
{
  "amount": 25000,
  "currency": "RLUSD",
  "userId": "operator-user-id"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| amount | number | Yes | Deposit amount (> 0) |
| currency | string | Yes | Currency code |
| userId | string | No | User making the deposit (defaults to `system`) |

**Response** `201 Created`
```json
{
  "id": "uuid",
  "poolId": "uuid",
  "userId": "operator-user-id",
  "amount": 25000,
  "currency": "RLUSD",
  "txHash": null,
  "status": "confirmed",
  "createdAt": "2026-03-14T12:00:00.000Z",
  "updatedAt": "2026-03-14T12:00:00.000Z"
}
```

---

## Reserves

### `GET /api/pools/:id/reserves`

Get the reserve account balance for a pool.

**Response** `200 OK`
```json
{
  "id": "uuid",
  "poolId": "uuid",
  "availableBalance": 75000,
  "lockedBalance": 15000,
  "totalDeposited": 90000,
  "totalWithdrawn": 0,
  "createdAt": "2026-03-14T12:00:00.000Z",
  "updatedAt": "2026-03-14T12:00:00.000Z"
}
```

---

## Quotes

### `POST /api/quotes`

Generate an underwriting quote with actuarial pricing and AI memo.

**Request Body**
```json
{
  "poolId": "uuid",
  "coverageType": "flight_delay",
  "flightNumber": "UA100",
  "airline": "United Airlines",
  "origin": "JFK",
  "destination": "LAX",
  "departureDate": "2026-03-20",
  "triggerThresholdMinutes": 30,
  "requestedPayout": 500
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| poolId | uuid | Yes | Target insurance pool |
| coverageType | enum | Yes | Coverage type (must match pool) |
| flightNumber | string | Yes | Flight number (e.g., `UA100`) |
| airline | string | Yes | Airline name |
| origin | string | Yes | Origin airport code |
| destination | string | Yes | Destination airport code |
| departureDate | string | Yes | Departure date (YYYY-MM-DD) |
| triggerThresholdMinutes | integer | Yes | Delay minutes to trigger payout (> 0) |
| requestedPayout | number | Yes | Requested payout amount (> 0) |

**Response** `201 Created`
```json
{
  "id": "uuid",
  "poolId": "uuid",
  "coverageType": "flight_delay",
  "flightNumber": "UA100",
  "airline": "United Airlines",
  "origin": "JFK",
  "destination": "LAX",
  "departureDate": "2026-03-20",
  "triggerThresholdMinutes": 30,
  "requestedPayout": 500,
  "probabilityOfTrigger": 0.12,
  "expectedLoss": 60,
  "riskLoad": 18,
  "expenseLoad": 6.24,
  "bufferLoad": 0,
  "premium": 84.24,
  "recommendation": "approve",
  "confidenceBand": "high",
  "reserveImpact": {
    "newExpectedOutstandingLiabilities": 15500,
    "reserveSufficiencyBefore": 1.52,
    "reserveSufficiencyAfter": 1.48,
    "solvencyBufferBefore": 0.35,
    "solvencyBufferAfter": 0.33
  },
  "drivers": ["Seasonal risk elevated (month 3, factor 1.05)"],
  "warnings": [],
  "memoMarkdown": "## Underwriting Memo\n\n...",
  "status": "pending",
  "expiresAt": "2026-03-14T12:30:00.000Z",
  "createdAt": "2026-03-14T12:00:00.000Z",
  "updatedAt": "2026-03-14T12:00:00.000Z",
  "underwritingResult": { /* full UnderwritingResult */ }
}
```

**Status Codes**
- `201` -- Quote generated
- `400` -- Validation error or pool not active
- `404` -- Pool not found

**Notes**
- Quotes expire after 30 minutes
- AI memo generation is best-effort (quote succeeds even if AI fails)
- The `underwritingResult` field includes the full actuarial breakdown

---

### `GET /api/quotes/:id`

Get a single quote by ID.

**Response** `200 OK` -- PolicyQuote object

---

### `POST /api/quotes/:id/accept`

Accept a pending quote.

**Request Body** (optional)
```json
{
  "policyholderId": "uuid"
}
```

**Response** `200 OK` -- Updated PolicyQuote (status: `accepted`)

**Status Codes**
- `200` -- Quote accepted
- `400` -- Quote not pending, or quote expired
- `404` -- Quote not found

---

## Policies

### `POST /api/policies`

Issue a policy from an accepted quote.

**Request Body**
```json
{
  "quoteId": "uuid",
  "policyholderId": "uuid",
  "premiumTxHash": null
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| quoteId | uuid | Yes | ID of accepted quote |
| policyholderId | uuid | Yes | ID of the policyholder |
| premiumTxHash | string | No | XRPL tx hash if premium was paid on-chain |

**Response** `201 Created`
```json
{
  "id": "uuid",
  "quoteId": "uuid",
  "poolId": "uuid",
  "policyholderId": "uuid",
  "flightNumber": "UA100",
  "airline": "United Airlines",
  "origin": "JFK",
  "destination": "LAX",
  "departureDate": "2026-03-20",
  "triggerThresholdMinutes": 30,
  "payoutAmount": 500,
  "premiumPaid": 84.24,
  "status": "active",
  "premiumTxHash": "MOCK_TX_000001",
  "createdAt": "2026-03-14T12:00:00.000Z",
  "updatedAt": "2026-03-14T12:00:00.000Z"
}
```

**Status Codes**
- `201` -- Policy issued
- `400` -- Quote not accepted, or insufficient reserves
- `404` -- Quote or policyholder not found

---

### `GET /api/policies`

List policies with optional filters.

**Query Parameters**
| Param | Type | Description |
|-------|------|-------------|
| poolId | string | Filter by pool |
| status | string | Filter by status (`quoted`, `active`, `claimed`, `expired`, `cancelled`) |
| policyholderId | string | Filter by policyholder |

**Response** `200 OK`
```json
{
  "policies": [ /* Policy objects */ ],
  "total": 2
}
```

---

### `GET /api/policies/:id`

Get a single policy by ID.

**Response** `200 OK` -- Policy object

---

## Triggers

### `POST /api/triggers/ingest`

Ingest a flight delay trigger event from an external data source.

**Request Body**
```json
{
  "flightNumber": "UA100",
  "departureDate": "2026-03-20",
  "actualDelayMinutes": 47,
  "source": "flightaware",
  "rawDataJson": {
    "scheduledDeparture": "2026-03-20T08:00:00Z",
    "actualDeparture": "2026-03-20T08:47:00Z"
  }
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| flightNumber | string | Yes | Flight number |
| departureDate | string | Yes | Departure date (YYYY-MM-DD) |
| actualDelayMinutes | integer | Yes | Actual delay in minutes (>= 0) |
| source | string | Yes | Data source identifier |
| rawDataJson | object | No | Raw event data for audit |

**Response** `200 OK`
```json
{
  "id": "uuid",
  "flightNumber": "UA100",
  "departureDate": "2026-03-20",
  "actualDelayMinutes": 47,
  "outcome": "triggered",
  "source": "flightaware",
  "createdAt": "2026-03-14T12:00:00.000Z"
}
```

---

### `POST /api/triggers/simulate`

Simulate a trigger event for testing. Automatically evaluates claims for matched policies.

**Request Body**
```json
{
  "flightNumber": "UA100",
  "departureDate": "2026-03-20",
  "delayMinutes": 47
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| flightNumber | string | Yes | Flight number |
| departureDate | string | Yes | Departure date |
| delayMinutes | integer | Yes | Simulated delay in minutes (>= 0) |

**Response** `200 OK`
```json
{
  "triggerEventId": "uuid",
  "flightNumber": "UA100",
  "departureDate": "2026-03-20",
  "actualDelayMinutes": 47,
  "outcome": "triggered",
  "affectedPolicies": 1,
  "claimsCreated": 1
}
```

**Notes**
- The simulate endpoint auto-evaluates claims for all matched active policies
- Duplicate claims are silently skipped

---

## Claims

### `POST /api/claims/evaluate`

Evaluate a claim for a specific policy and trigger event.

**Request Body**
```json
{
  "policyId": "uuid",
  "triggerEventId": "uuid"
}
```

**Response** `201 Created`
```json
{
  "claimId": "uuid",
  "policyId": "uuid",
  "triggerMet": true,
  "triggerReason": "Flight delayed 47min >= 30min threshold",
  "payoutAmount": 500,
  "claimStatus": "approved",
  "memoMarkdown": "## Claims Memo\n\n...",
  "settlementIntentId": "uuid"
}
```

**Status Codes**
- `201` -- Claim evaluated
- `400` -- Duplicate claim for this policy+trigger pair
- `404` -- Policy or trigger event not found

---

### `GET /api/claims`

List claims with optional filters.

**Query Parameters**
| Param | Type | Description |
|-------|------|-------------|
| policyId | string | Filter by policy |
| status | string | Filter by status (`pending`, `approved`, `declined`, `paid`) |

**Response** `200 OK`
```json
{
  "claims": [ /* Claim objects */ ],
  "total": 1
}
```

---

### `GET /api/claims/:id`

Get a single claim by ID.

**Response** `200 OK`
```json
{
  "id": "uuid",
  "policyId": "uuid",
  "triggerEventId": "uuid",
  "triggerMet": true,
  "triggerReason": "Flight delayed 47min >= 30min threshold",
  "payoutAmount": 500,
  "status": "approved",
  "memoMarkdown": "## Claims Memo\n\n...",
  "aiRunId": "uuid",
  "createdAt": "2026-03-14T12:00:00.000Z",
  "updatedAt": "2026-03-14T12:00:00.000Z"
}
```

---

## Error Response Format

All errors follow a consistent format:

```json
{
  "error": "Human-readable error message",
  "details": {
    "field": "Additional context"
  }
}
```

| Status Code | Error Type | Description |
|-------------|-----------|-------------|
| 400 | ValidationError | Invalid request body or business rule violation |
| 404 | NotFoundError | Entity not found |
| 409 | DuplicateClaimError | Claim already exists for this policy+trigger |
| 500 | Internal Server Error | Unexpected error (adapter failure, DB error) |

Zod validation errors return 400 with the Zod error object as the response body.

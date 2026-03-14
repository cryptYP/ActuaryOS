# ActuaryOS Demo Script

## Setup
```bash
docker-compose up -d
pnpm install
pnpm db:generate
pnpm db:migrate
pnpm db:seed
pnpm --filter api dev
```

## Demo Flow

### 1. Health Check
```bash
curl http://localhost:3001/api/health
```

### 2. View Pool
```bash
curl http://localhost:3001/api/pools
```

### 3. View Reserves
```bash
curl http://localhost:3001/api/pools/{poolId}/reserves
```

### 4. Generate Quote
```bash
curl -X POST http://localhost:3001/api/quotes \
  -H "Content-Type: application/json" \
  -H "X-User-Id: {userId}" \
  -d '{
    "poolId": "{poolId}",
    "coverageType": "FLIGHT_DELAY",
    "coverageAmount": 500,
    "inputData": {
      "flightNumber": "AA100",
      "origin": "JFK",
      "destination": "LAX",
      "date": "2026-04-15"
    }
  }'
```

### 5. Issue Policy
```bash
curl -X POST http://localhost:3001/api/policies \
  -H "Content-Type: application/json" \
  -d '{
    "quoteId": "{quoteId}",
    "policyholderId": "{phId}",
    "startDate": "2026-04-01T00:00:00Z",
    "endDate": "2026-04-30T00:00:00Z"
  }'
```

### 6. Simulate Flight Delay
```bash
curl -X POST http://localhost:3001/api/triggers/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "poolId": "{poolId}",
    "eventType": "FLIGHT_DELAY",
    "eventData": { "flightNumber": "AA100", "delayMinutes": 90 }
  }'
```

### 7. Evaluate Claim
```bash
curl -X POST http://localhost:3001/api/claims/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "triggerId": "{triggerId}",
    "policyId": "{policyId}"
  }'
```

### 8. Create Payout
```bash
curl -X POST http://localhost:3001/api/payouts \
  -H "Content-Type: application/json" \
  -d '{ "claimId": "{claimId}" }'
```

### 9. Check Dashboard
```bash
curl http://localhost:3001/api/dashboard/summary?poolId={poolId}
```

### 10. View Audit Trail
```bash
curl http://localhost:3001/api/audit
```

## Key Talking Points

1. **AI-native underwriting**: Every quote gets an AI-generated underwriting memo
2. **Actuarial rigor**: Real pricing model with expected loss, risk loads, and concentration penalties
3. **Reserve transparency**: Real-time sufficiency ratios and stress testing
4. **Programmable payouts**: Parametric triggers → automatic claims → XRPL settlement
5. **Sponsor integration**: XRPL for payments, Liquid for reserve management, Anthropic + Gemini for AI

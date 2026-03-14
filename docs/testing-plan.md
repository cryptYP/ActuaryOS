# ActuaryOS Testing Plan

## Unit Tests

### packages/actuarial
- Pricing: expected loss, risk load, premium computation, concentration scoring
- Reserves: sufficiency ratios, solvency buffers, post-policy impact
- Scenarios: stress test calculations, flight delay lookups

### packages/ai
- Mock provider returns correct fixture responses
- Prompt templates generate valid prompts
- Orchestrator routes to correct provider

### packages/adapters
- Mock XRPL: balance tracking, payment processing, transaction history
- Mock Liquid: quote generation, execution, market snapshots
- Mock Flight Data: probability lookups, season modifiers

## Integration Tests

### packages/core
- Quote pipeline: input → extraction → pricing → memo → quote record
- Claims pipeline: trigger → evaluation → payout intent
- Reserve operations: deposit → lock → release → snapshot

### apps/api
- All 33 endpoints return correct response format
- Validation rejects invalid input
- Error handling returns proper error responses

## End-to-End (Smoke Test)

`scripts/smoke-test.ts` runs the full happy path:
1. Health check
2. Create pool + deposit
3. Generate quote + issue policy
4. Simulate trigger + evaluate claim
5. Create payout
6. Check dashboard + audit log

## Running Tests

```bash
# All tests
pnpm test

# Specific package
pnpm --filter @actuaryos/actuarial test

# Watch mode
pnpm --filter @actuaryos/actuarial test:watch
```

# ActuaryOS API Specification

Base URL: `http://localhost:3001/api`

## Health
- `GET /health` — Server health check

## Pools
- `POST /pools` — Create insurance pool
- `GET /pools` — List all pools
- `GET /pools/:id` — Get pool details
- `PATCH /pools/:id` — Update pool

## Deposits
- `POST /pools/:id/deposits` — Add capital deposit

## Reserves
- `GET /pools/:id/reserves` — Get reserve state
- `GET /pools/:id/snapshots` — Get reserve snapshots

## Quotes
- `POST /quotes` — Generate policy quote (full pipeline)
- `GET /quotes/:id` — Get quote details

## Policies
- `POST /policies` — Issue policy from quote
- `GET /policies` — List policies
- `GET /policies/:id` — Get policy details

## Triggers
- `POST /triggers/simulate` — Simulate trigger event
- `POST /triggers/ingest` — Ingest external trigger

## Claims
- `POST /claims/evaluate` — Evaluate claim from trigger
- `GET /claims` — List claims
- `GET /claims/:id` — Get claim details

## Payouts
- `POST /payouts` — Create payout intent
- `GET /payouts/:id` — Get payout details

## Reserve Terminal (Liquid Integration)
- `POST /reserve-terminal/quote` — Quote reserve rebalance
- `POST /reserve-terminal/rebalance` — Execute rebalance
- `GET /reserve-terminal/executions` — List executions

## Wallet
- `POST /wallet/session` — Create wallet session
- `GET /wallet/session` — Get active session

## XRPL
- `POST /xrpl/payment-intent` — Create XRPL payment
- `POST /xrpl/payout-intent` — Create XRPL payout
- `POST /xrpl/webhook/mock` — Mock XRPL webhook

## AI
- `POST /ai/underwrite` — Generate underwriting memo
- `POST /ai/reserve-memo` — Generate reserve analysis
- `GET /ai/runs/:id` — Get AI run details

## Audit
- `GET /audit` — Query audit log

## Dashboard
- `GET /dashboard/summary` — Pool dashboard summary

## Authentication

Demo-grade: pass `X-User-Id` header with a valid user ID.

## Response Format

All endpoints return:
```json
{
  "success": true,
  "data": { ... },
  "timestamp": "2026-03-14T..."
}
```

Error responses:
```json
{
  "success": false,
  "error": "Error message",
  "timestamp": "2026-03-14T..."
}
```

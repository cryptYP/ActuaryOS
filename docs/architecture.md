# ActuaryOS Architecture

## System Overview

ActuaryOS is a pnpm monorepo with a layered architecture. External systems are accessed only through typed adapter interfaces, making the core logic portable and testable.

```
+---------------------------------------------------+
|                    apps/web                        |
|  Next.js 15 App Router                            |
|  - API Route Handlers (thin JSON I/O)             |
|  - React pages + components                       |
|  - lib/server/services.ts (service factory)       |
|  - lib/server/context.ts (ServiceContext factory)  |
|  - lib/server/api-helpers.ts (error handling)      |
+------------------------+--------------------------+
                         |
                         | ServiceContext { db, adapters, eventBus }
                         |
+------------------------v--------------------------+
|                  packages/core                     |
|  14 Service Modules (stateless orchestrators)      |
|                                                    |
|  PoolService          QuoteService                 |
|  PolicyService        ClaimService                 |
|  PayoutService        SettlementService            |
|  ReserveService       TriggerService               |
|  LiquidReserveService DashboardService             |
|  UnderwritingService  AiOrchestrationService       |
|  AuditService         InMemoryEventBus             |
+----+--------+--------+--------+------------------+
     |        |        |        |
     v        v        v        v
+---------+------+--------+---------+
|packages/|packa-|packages|packages/|
|actuarial|ges/ai|/adapt- |data     |
|         |      |ers     |         |
|pricing  |Gemini|MockXrpl|schema   |
|reserve  |Anthro|LiveXrpl|repos    |
|solvency |Mock  |MockLiq.|seed     |
|concentr.|prompts|MockFlt|db       |
|flt-risk |      |        |         |
|underwr. |      |        |         |
+---------+------+--------+---------+
                         |
                  +------v------+
                  |  PostgreSQL  |
                  |  23 tables   |
                  +-------------+
```

## Package Dependency Graph

```
apps/web
  -> packages/core
  -> packages/types
  -> packages/config

packages/core
  -> packages/actuarial
  -> packages/ai
  -> packages/data
  -> packages/types

packages/actuarial
  -> packages/types

packages/adapters
  -> packages/types
  -> xrpl (npm)

packages/ai
  -> packages/types
  -> @google/genai (npm)
  -> @anthropic-ai/sdk (npm)

packages/config
  -> packages/types
  -> packages/adapters
  -> packages/ai
  -> packages/core

packages/data
  -> packages/types
  -> drizzle-orm (npm)
```

## Service Interaction Map

### PoolService
- Creates pools and their associated reserve accounts
- Validates pool slug uniqueness
- Enforces status transition rules (draft -> active -> paused/closed)
- Emits `pool.created` events

### QuoteService (main orchestration point)
- Validates pool is active
- Retrieves reserve account state and existing policies
- Calls `UnderwritingService.evaluateApplication` for actuarial pricing
- Calls `AiOrchestrationService.underwrite` for AI memo (best-effort)
- Persists `PolicyQuote` and `UnderwritingDecision`
- Emits `quote.generated` and `quote.accepted` events

### UnderwritingService (pure orchestration, no persistence)
- Calls `FlightDataAdapter.getHistoricalDelayRate` and `getWeatherRisk`
- Calls `assessFlightRisk` (actuarial engine)
- Calls `calculatePremium` (actuarial engine)
- Calls `assessReserveImpact` (actuarial engine)
- Calls `calculateConcentrationScore` (actuarial engine)
- Calls `assembleUnderwritingResult` (actuarial engine)

### PolicyService
- Validates quote is accepted and not expired
- Creates XRPL payment intent for premium collection
- Calls `ReserveService.earmarkForPolicy` to lock reserves
- Emits `policy.issued` events

### TriggerService
- Ingests flight delay events (real or simulated)
- Matches events against active policies by flight number + departure date
- Emits `trigger.ingested` events

### ClaimService
- Evaluates claims: compares actual delay against trigger threshold
- Auto-approves when trigger is met, creates `PayoutIntent`
- Calls `AiOrchestrationService.generateClaimsMemo` (best-effort)
- Emits `claim.evaluated` and `claim.approved` events
- Prevents duplicate claims per policy+trigger pair

### PayoutService
- Manages payout intent lifecycle
- Calls `SettlementService.settleOnChain` for XRPL settlement
- Calls `ReserveService.releaseForPayout` to deduct locked reserves
- Updates claim status to "paid"
- Emits `payout.created` and `payout.submitted` events

### SettlementService
- Creates XRPL payout intent via adapter
- Executes payout via adapter
- Records `ChainTransaction` and `SettlementEvent` in DB
- Emits `xrpl.tx.recorded` events

### ReserveService
- Manages reserve account balances (available, locked, deposited, withdrawn)
- `earmarkForPolicy`: moves funds from available to locked
- `releaseForPayout`: deducts from locked balance
- `recordDeposit`: increases available balance, creates XRPL payment intent
- `takeSnapshot`: records point-in-time reserve state

### LiquidReserveService
- `quoteDeployment`: calculates surplus, validates against reserve floor, gets Liquid quote
- `executeDeployment`: executes via Liquid adapter, deducts from available reserves
- `quoteUnwind`: quotes a position unwind with projected post-action metrics
- Emits `reserve.quoted` and `reserve.executed` events

### DashboardService
- Aggregates metrics: total reserves, liabilities, sufficiency ratio, solvency buffer, loss ratio
- Counts active policies, total premium earned, total claims paid
- Returns last 20 audit log entries as recent events

### AiOrchestrationService
- `underwrite`: Gemini for feature extraction + Anthropic for narrative memo
- `generateReserveMemo`: Anthropic generates reserve health analysis
- `generateClaimsMemo`: Anthropic generates claims decision explanation
- Records `AiRun` and `AiArtifact` for every AI call
- Emits `ai.memo.generated` events

### AuditService
- `log`: writes individual audit log entries
- `query`: retrieves audit logs with flexible filters
- `setupEventListener`: subscribes to all EventBus events via wildcard and auto-logs them

---

## Data Flow: Quote Generation

```
Client POST /api/quotes
  |
  v
QuoteService.generateQuote
  |
  +-> PoolService.getById (validate pool is active)
  +-> reserveAccountRepo.getByPoolId (get reserve state)
  +-> policyRepo.list (get existing policies for concentration)
  |
  +-> UnderwritingService.evaluateApplication
  |     +-> flightDataAdapter.getHistoricalDelayRate
  |     +-> flightDataAdapter.getWeatherRisk
  |     +-> assessFlightRisk (actuarial)
  |     +-> calculatePremium (actuarial)
  |     +-> assessReserveImpact (actuarial)
  |     +-> calculateConcentrationScore (actuarial)
  |     +-> assembleUnderwritingResult (actuarial)
  |
  +-> AiOrchestrationService.underwrite (best-effort)
  |     +-> gemini.generateStructured (feature extraction)
  |     +-> anthropic.generateMemo (underwriting memo)
  |     +-> aiRunRepo.create / update
  |     +-> aiArtifacts.insert
  |
  +-> policyQuoteRepo.create (persist quote)
  +-> underwritingDecisions.insert (persist decision)
  +-> eventBus.emit(quoteGenerated)
  |
  v
Return PolicyQuote + UnderwritingResult
```

## Data Flow: Claim Evaluation + Payout

```
Client POST /api/claims/evaluate
  |
  v
ClaimService.evaluateClaim
  |
  +-> policyRepo.getById (get policy)
  +-> triggerEventRepo.getById (get trigger event)
  +-> claimRepo.list (check for duplicates)
  |
  +-- actualDelay >= threshold?
  |     YES -> claimStatus = 'approved', payoutAmount = policy.payoutAmount
  |     NO  -> claimStatus = 'declined', payoutAmount = 0
  |
  +-> AiOrchestrationService.generateClaimsMemo (best-effort)
  +-> claimRepo.create (persist claim)
  |
  +-- if triggerMet:
  |     +-> payoutIntentRepo.create (create payout intent)
  |     +-> policyRepo.updateStatus (mark 'claimed')
  |
  +-> eventBus.emit(claimEvaluated)
  +-> eventBus.emit(claimApproved) [if approved]
  |
  v
Return ClaimResult

---

PayoutService.executePayout (separate call)
  |
  +-> payoutIntentRepo.getById
  +-> SettlementService.settleOnChain
  |     +-> xrplAdapter.createPayoutIntent
  |     +-> xrplAdapter.executePayout
  |     +-> chainTransactionRepo.create
  |     +-> settlementEvents.insert
  |     +-> eventBus.emit(xrplTxRecorded)
  |
  +-> payoutIntentRepo.updateStatus ('confirmed')
  +-> ReserveService.releaseForPayout
  +-> claimRepo.updateStatus ('paid')
  +-> eventBus.emit(payoutSubmitted)
```

## Data Flow: Reserve Rebalance

```
Client POST /api/reserves/quote
  |
  v
LiquidReserveService.quoteDeployment
  |
  +-> reserveAccountRepo.getByPoolId (get available balance)
  +-> poolRepo.getById (get reserve minimum)
  +-> surplus = available - reserveMinimum
  +-> validate: notional <= surplus
  +-> liquidAdapter.quoteReserveDeployment (get cost, slippage, yield)
  +-> calculate postActionReserveRatio, postActionSolvencyBuffer
  +-> reserveRebalanceIntentRepo.create (persist intent, 5-min TTL)
  +-> eventBus.emit(reserveQuoted)
  |
  v
Return ReserveQuote

---

Client POST /api/reserves/execute
  |
  v
LiquidReserveService.executeDeployment
  |
  +-> reserveRebalanceIntentRepo.getById (validate pending, not expired)
  +-> liquidAdapter.executeReserveDeployment
  +-> reserveAccountRepo.updateBalances (deduct from available)
  +-> reserveExecutionRepo.create (record execution)
  +-> reserveRebalanceIntentRepo.updateStatus ('completed')
  +-> eventBus.emit(reserveExecuted)
```

## Adapter Pattern

All external systems are accessed through typed interfaces defined in `packages/types/src/adapters.ts`. The `AdapterRegistry` is a factory object that lazy-loads adapters based on environment variables:

```typescript
interface AdapterRegistry {
  xrpl: XrplAdapter;        // 13 methods (payment, payout, escrow, account queries)
  liquid: LiquidAdapter;     // 6 methods (deploy, unwind, status, market snapshot)
  flightData: FlightDataAdapter;  // 3 methods (status, historical, weather)
  gemini: AIProvider;        // 3 methods (structured, text, memo)
  anthropic: AIProvider;     // 3 methods (structured, text, memo)
  eventBus: EventBus;        // 3 methods (emit, on, off)
}
```

The registry uses lazy getters with a cache map. Each getter checks the environment (`XRPL_ADAPTER`, `AI_PROVIDER`, etc.) and returns either a live or mock adapter. This means:

- Tests use mock adapters by default (no env vars needed)
- Dev uses mock adapters (set in `.env.example`)
- Production or demo can switch to live by changing a single env var

Mock adapters implement the same interface with deterministic, fixture-based responses. This ensures the full pipeline works identically regardless of adapter selection.

## Trust Boundaries

```
+------------------+     +-------------------+     +------------------+
|   Untrusted      |     |   Trusted         |     |   External       |
|                  |     |                   |     |   (semi-trusted) |
|  HTTP Requests   | --> |  Zod Validation   | --> |  XRPL Testnet    |
|  (API Routes)    |     |  Service Layer    |     |  Gemini API      |
|                  |     |  Actuarial Engine |     |  Anthropic API   |
|                  |     |  PostgreSQL       |     |  Liquid Network  |
+------------------+     +-------------------+     +------------------+
```

- **API Route boundary**: All incoming request bodies are validated with Zod schemas before reaching services. Invalid requests return 400 with structured error messages.
- **Adapter boundary**: External adapter calls are wrapped in try/catch. AI calls are best-effort (service continues with fallback memo if AI fails). XRPL payment intents in dev are non-critical.
- **Database boundary**: Drizzle ORM with parameterized queries prevents SQL injection. Numeric fields use PostgreSQL `numeric` type for precision.
- **AI output boundary**: AI-generated memos are stored as markdown strings. They do not control system behavior -- the actuarial engine makes all pricing and decision logic independently.

## EventBus Flow

The `InMemoryEventBus` implements a typed pub/sub system with 16 domain event types:

```
pool.created        -> AuditService (auto-log)
deposit.requested   -> AuditService
deposit.confirmed   -> AuditService
quote.generated     -> AuditService
quote.accepted      -> AuditService
policy.issued       -> AuditService
trigger.ingested    -> AuditService
claim.evaluated     -> AuditService
claim.approved      -> AuditService
payout.created      -> AuditService
payout.submitted    -> AuditService
payout.confirmed    -> AuditService
reserve.quoted      -> AuditService
reserve.executed    -> AuditService
ai.memo.generated   -> AuditService
xrpl.tx.recorded    -> AuditService
```

`AuditService.setupEventListener` subscribes to all events via wildcard (`*`) and writes each to the `audit_logs` table with event type, entity type/ID, user ID, payload JSON, and correlation ID. This provides a complete, queryable audit trail without any service needing to explicitly call the audit service.

Each event carries:
- `id`: UUID
- `type`: One of the 16 `DomainEventType` values
- `entityType` / `entityId`: The entity that changed
- `payload`: Typed payload (e.g., `PoolCreatedPayload`, `ClaimEvaluatedPayload`)
- `userId`: Who caused the event (nullable for system events)
- `correlationId`: Links related events in a workflow
- `occurredAt`: Timestamp

Typed factory functions (`poolCreated`, `claimEvaluated`, etc.) ensure compile-time correctness between event type and payload shape.

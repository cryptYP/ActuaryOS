# ActuaryOS

**AI-native actuarial infrastructure for programmable insurance pools, reserve analytics, and automated stablecoin payouts.**

> "Instead of building another crypto dashboard, we built a modern operating system for pooled risk, reserve management, and automated payouts."

---

## Live Deployment

**Production URL:** [https://actuaryos.vercel.app](https://actuaryos.vercel.app)

ActuaryOS is deployed on Vercel as a single Next.js 15 application. The frontend and backend (API routes) are served from the same deployment — no separate backend host is required.

To use ActuaryOS:

1. Visit [actuaryos.vercel.app](https://actuaryos.vercel.app)
2. Click **Launch Dashboard** to access the operator interface
3. Explore underwriting, claims, pools, reserve terminal, and audit modules

> **Note:** API routes run in Vercel Serverless Functions. All adapters default to `mock` mode unless live environment variables are configured in Vercel Project Settings.

---

## Architecture

```
+---------------------------------------------------+
|              Next.js 15 Frontend                   |
|  Dashboard | Underwrite | Terminal | Claims        |
+------------------------+--------------------------+
                         |
                    API Routes
                  (thin handlers)
                         |
+------------------------v--------------------------+
|              Service Layer (14 services)            |
|  Pool | Quote | Policy | Claim | Payout | Reserve  |
|  Trigger | Settlement | LiquidReserve | Dashboard  |
|  Underwriting | AiOrchestration | Audit | Events   |
+----+------------+---------------+-----------------+
     |            |               |
+----v----+ +----v----+   +------v-------+
|Actuarial| |   AI    |   |   Adapters   |
| Engine  | |Gemini + |   | XRPL |Liquid |
| 6 mods  | |Anthropic|   | Event Data   |
+---------+ +---------+   +--------------+
     |            |               |
     +------------+---------------+
                  |
           +------v------+
           |  PostgreSQL  |
           |  (Drizzle)   |
           |  23 tables   |
           +-------------+
```

### Monorepo Structure

```
ActuaryOS/
  apps/
    web/              Next.js 15 app (frontend + API routes)
  packages/
    types/            Domain entities, enums, API schemas (Zod), adapter interfaces
    actuarial/        Pure actuarial engine (pricing, reserve, solvency, concentration, risk scoring, underwriting)
    adapters/         XRPL (mock + live), Liquid (mock), Event Data (mock)
    ai/               Gemini provider, Anthropic provider, Mock provider, prompt templates
    config/           Zod-validated env config, AdapterRegistry factory
    core/             14 service modules, EventBus, error types, ServiceContext DI
    data/             Drizzle ORM schema (23 tables), repositories, seed script, migrations
```

---

## Deploying on Vercel

ActuaryOS is a pnpm monorepo. The Vercel deployment is configured via `vercel.json` at the repo root:

```json
{
  "buildCommand": "cd apps/web && next build",
  "outputDirectory": "apps/web/.next",
  "installCommand": "pnpm install",
  "framework": "nextjs"
}
```

### Deployment Steps

1. Import the repository in [Vercel](https://vercel.com/new)
2. Vercel auto-detects the monorepo and uses `vercel.json` settings
3. Set required environment variables in **Project Settings > Environment Variables**
4. Deploy

> **Important:** After changing any environment variable in Vercel, you must redeploy for changes to take effect. You can trigger a redeploy from the Vercel dashboard or by pushing a new commit.

### Environment Variables

Configure these in Vercel Project Settings for production. For local development, copy `.env.example` to `.env`.

| Variable | Production Value | Description |
|----------|-----------------|-------------|
| `DATABASE_URL` | Your hosted PostgreSQL URL | PostgreSQL connection string (e.g., Neon, Supabase, Railway) |
| `XRPL_ADAPTER` | `mock` or `live` | Controls XRPL adapter selection |
| `LIQUID_ADAPTER` | `mock` or `live` | Controls Liquid adapter selection |
| `AI_PROVIDER` | `mock` or `live` | Controls AI provider selection |
| `FLIGHT_DATA_ADAPTER` | `mock` | Controls event data adapter |
| `XRPL_NETWORK` | `testnet` | `mainnet`, `testnet`, or `devnet` |
| `XRPL_WSS_URL` | `wss://s.altnet.rippletest.net:51233` | XRPL WebSocket endpoint |
| `XRPL_OPERATOR_SEED` | *(required for live)* | XRPL wallet seed for the operator account |
| `XRPL_RLUSD_ISSUER` | *(required for live)* | RLUSD issuer address on XRPL |
| `GEMINI_API_KEY` | *(required when AI_PROVIDER=live)* | Google Gemini API key |
| `ANTHROPIC_API_KEY` | *(required when AI_PROVIDER=live)* | Anthropic API key |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-20250514` | Anthropic model ID |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model ID |
| `NEXT_PUBLIC_APP_URL` | `https://actuaryos.vercel.app` | Public URL of the application |
| `NODE_ENV` | `production` | Runtime environment |

**Tip:** Set `NEXT_PUBLIC_APP_URL` to your actual Vercel deployment URL. Vercel also provides `VERCEL_URL` automatically, but explicitly setting `NEXT_PUBLIC_APP_URL` ensures consistency.

**Mock mode:** All adapters default to `mock`, which uses deterministic in-memory fixtures. The app is fully functional in mock mode — no external services, database, or API keys required. This is what the live demo at [actuaryos.vercel.app](https://actuaryos.vercel.app) uses.

---

## Sponsor Integrations

### Ripple / XRPL

- **RLUSD premium payments**: Every policy purchase creates an XRPL payment intent for the premium amount in RLUSD
- **Claim payouts**: Approved claims are settled on-chain via XRPL with full transaction recording
- **Escrow-based reserve locking**: `XrplAdapter` interface includes `createEscrow` and `releaseEscrow` for conditional reserve locking
- **Auditable transaction timeline**: Every XRPL transaction is recorded in `chain_transactions` with txHash, ledger index, explorer URL, and memo
- **Live adapter**: `XrplLiveAdapter` connects to XRPL testnet via WebSocket, uses the official `xrpl` SDK (v4.4.0), supports Payment and EscrowCreate transaction types
- **Account queries**: `getAccountInfo` and `getAccountTransactions` for balance and history lookups

### Liquid Network (Blockstream)

- **Reserve Terminal**: Trading-adjacent capital allocation interface for deploying idle reserves
- **Quote/deploy/unwind workflow**: Operators can quote a reserve deployment (with estimated cost, slippage, and yield), execute it, or unwind positions
- **Strategy selection**: Conservative (3.5% yield), balanced (6.2%), aggressive (11.8%) deployment strategies
- **Post-action projections**: Every reserve action shows projected reserve ratio and solvency buffer after execution
- **Market snapshots**: Real-time liquidity, utilization rate, yield, and volatility data from the Liquid adapter

### Anthropic (Claude)

- **Underwriting memos**: Formal actuarial reasoning memos generated for every quote, covering risk drivers, premium adequacy, reserve impact, concentration risk, scenario sensitivity, and recommendation rationale
- **Claims decision memos**: Structured claims evaluation documents explaining trigger evaluation, payout determination, financial impact, and decision rationale
- **Reserve health memos**: Pool-level reserve adequacy analysis with stress test commentary and risk flags
- **Audit trail**: Every AI-generated memo is stored as an `AiArtifact` linked to an `AiRun` record with provider, model, token usage, and duration

### Google (Gemini)

- **Structured feature extraction**: Parses raw application text into typed underwriting features
- **Event data normalization**: Extracts structured fields from unstructured event data
- **Dual-AI pipeline**: Gemini handles extraction (fast, structured), Anthropic handles reasoning (deep, narrative)

---

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Frontend | Next.js 15, React 19, Tailwind, shadcn/ui | App Router, light/dark mode, institutional feel |
| State | Zustand, React Query | Minimal boilerplate, server state management |
| Charts | Recharts | Composable, React-native charts |
| Backend | Next.js Route Handlers | Zero CORS, single deployable, Vercel-ready |
| Database | PostgreSQL + Drizzle ORM | Relational, migration-safe, type-safe queries |
| Blockchain | xrpl 4.4.0 | Official XRPL SDK, testnet support |
| AI | @google/genai, @anthropic-ai/sdk | Dual AI: extraction + reasoning |
| Animation | GSAP, Framer Motion | Spiral hero animation, transitions |
| Testing | Vitest | Fast, native ESM support |
| Monorepo | pnpm workspaces | Lightweight, reliable |

---

## What's Mocked vs Live

| Integration | Status | Notes |
|------------|--------|-------|
| XRPL Payments | Live (testnet) when `XRPL_ADAPTER=live` | `MockXrplAdapter` for dev with deterministic tx hashes |
| XRPL Escrow | Interface defined, mock implemented | Live calls via `EscrowCreate`/`EscrowFinish` ready |
| Liquid | Mocked | `MockLiquidAdapter` with realistic cost/slippage/yield fixtures |
| Gemini | Live when `AI_PROVIDER=live` | Feature extraction and parsing |
| Anthropic | Live when `AI_PROVIDER=live` | Reasoning memos (underwriting, claims, reserve) |
| Event Data | Mocked | Deterministic fixtures for event triggers |

---

## Local Development

Localhost instructions are included for development only. Production deployment is intended to be accessed through the Vercel-hosted frontend.

### Prerequisites

- Node.js 20+
- pnpm 9+
- Docker (for PostgreSQL, optional — mock mode works without a database)

### Quick Start

```bash
git clone https://github.com/prathamrn/ActuaryOS.git
cd ActuaryOS
cp .env.example .env
pnpm install
pnpm dev
```

This starts the app at `http://localhost:3000` in mock mode (no database or external services needed).

### With Database

```bash
docker compose up -d          # Start PostgreSQL
pnpm db:generate              # Generate Drizzle migrations
pnpm db:migrate               # Run migrations
pnpm db:seed                  # Seed demo data
pnpm dev                      # Start dev server
```

---

## Testing

```bash
pnpm test          # All tests (125 across 4 packages)
pnpm test:unit     # Unit tests only
pnpm smoke         # End-to-end smoke test against running API
```

### Test Coverage

| Package | Tests | Coverage |
|---------|-------|----------|
| `@actuaryos/actuarial` | 74 | Pricing, reserve, solvency, concentration, risk scoring, underwriting |
| `@actuaryos/adapters` | 37 | XRPL conformance, Liquid conformance, event data conformance |
| `@actuaryos/ai` | 9 | Mock provider, prompt templates |
| `@actuaryos/core` | 5 | EventBus, domain events |

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Build fails on Vercel | Ensure `vercel.json` is at repo root with correct `buildCommand` and `installCommand` |
| API routes return 500 | Check environment variables in Vercel Project Settings — adapters default to `mock` if not set |
| `NEXT_PUBLIC_APP_URL` is wrong | Update in Vercel env vars and redeploy |
| Database connection fails | Ensure `DATABASE_URL` points to a reachable PostgreSQL instance; mock mode works without a DB |
| XRPL transactions fail | Verify `XRPL_ADAPTER=live`, `XRPL_OPERATOR_SEED`, and `XRPL_RLUSD_ISSUER` are set |
| AI memos show template text | Set `AI_PROVIDER=live` with valid `GEMINI_API_KEY` and `ANTHROPIC_API_KEY` |
| pnpm install fails | Use pnpm 9+ and Node.js 20+; run `corepack enable` if pnpm is not available |

---

## Limitations

- Event data uses mock fixtures (no live external data API in MVP)
- Liquid SDK integration uses mock adapter with realistic but simulated market data
- XRPL escrow primitives are architected and mocked but not yet connected to live reserve locking
- Single-tenant in MVP (one organization, demo users)
- No real wallet signing UX (demo wallet mode — transactions are operator-signed)
- AI memos are best-effort — quote generation and claim evaluation succeed even if AI providers fail

## Future Work

- Live event data provider integrations
- Multi-coverage product support (weather, property, logistics, event cancellation)
- XRPL credentials-based pool permissions for permissioned capital pools
- Portfolio exposure heatmaps with geographic and temporal visualization
- Multi-tenant organization support with role-based access control
- Exportable regulator/auditor reports in PDF format
- Live Liquid Network integration for real reserve deployment
- Tiered payout structures with configurable thresholds
- WebSocket-based real-time dashboard updates via EventBus

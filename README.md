# ActuaryOS

AI-native actuarial infrastructure for programmable parametric insurance. Built for [B@BHacks 2026](https://babhacks.com).

ActuaryOS is a full-stack operating system that combines actuarial pricing engines, AI-powered underwriting, on-chain settlement (XRPL + Liquid Network), and an operator dashboard --- all wired together as a monorepo you can run locally in under two minutes.

## Features

**Actuarial Engine**
- Real-time parametric pricing with configurable risk, expense, and buffer loads
- Reserve sufficiency tracking, solvency stress testing, and concentration scoring
- Automated claim evaluation --- data in, payout out, no adjusters

**AI Underwriting**
- Dual-provider architecture (Anthropic Claude + Google Gemini) with automatic fallback
- Risk memos generated per-quote with probability assessment and reserve impact analysis
- Reserve health memos for rebalance decisions

**On-Chain Settlement**
- XRPL-native payouts with RLUSD
- Liquid Network reserve deployment for surplus yield management
- Full audit trail --- every state change is logged with correlation IDs

**Operator Dashboard**
- Pool management --- create pools, record deposits, activate/pause
- Underwriting workspace --- configure coverage, generate quotes, issue policies
- Claims & triggers --- simulate flight delays, auto-evaluate parametric claims
- Reserve terminal --- quote deployments/unwinds, execute rebalances
- Wallet integration, audit log, admin panel

## Architecture

```
apps/
  api/          Fastify backend (33 endpoints, Prisma ORM, PostgreSQL)
  web/          Next.js 15 frontend (React 19, TanStack Query, Tailwind)

packages/
  actuarial/    Pricing engine, stress scenarios, concentration analysis
  adapters/     XRPL, Liquid Network, flight data (mock + live)
  ai/           Claude + Gemini orchestration with fallback
  config/       Environment config, adapter registry
  core/         Domain services (pools, quotes, policies, claims, payouts, reserves)
  data/         Prisma schema, repositories, migrations
  testing/      Shared test fixtures
  types/        Zod schemas, domain types, API contracts
  ui/           Shared React component library (15 components)
```

The frontend runs on port 3000 and proxies all API calls to the Fastify backend on port 3001. Proxy routes in `apps/web/app/api/` transform frontend request shapes to match the backend's schemas and unwrap the `{success, data, error, timestamp}` response envelope.

## Prerequisites

- **Node.js** >= 20
- **pnpm** >= 9
- **Docker** (for PostgreSQL and Redis)

## Quick Start

```bash
# 1. Clone and install
git clone <repo-url> && cd ActuaryOS
pnpm install

# 2. Start PostgreSQL + Redis
docker-compose up -d

# 3. Set up environment
cp .env.example .env

# 4. Generate Prisma client, run migrations, seed database
pnpm db:generate
pnpm db:migrate
pnpm db:seed

# 5. Start the backend (port 3001)
pnpm --filter @actuaryos/api dev

# 6. Start the frontend (port 3000) --- in a second terminal
pnpm --filter @actuaryos/web dev
```

Open [http://localhost:3000](http://localhost:3000) to see the landing page. Click **Launch Dashboard** to enter the operator UI.

Or run the automated setup script:

```bash
pnpm setup     # docker-compose up, install, migrate, seed
```

## Environment Variables

Copy `.env.example` to `.env`. All features work out of the box with mock adapters --- no external API keys required for development.

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql://actuaryos:actuaryos@localhost:5432/actuaryos` | PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection string |
| `ANTHROPIC_API_KEY` | _(empty)_ | Anthropic Claude API key (optional --- mock AI used if empty) |
| `GEMINI_API_KEY` | _(empty)_ | Google Gemini API key (optional --- mock AI used if empty) |
| `USE_XRPL` | `false` | Enable live XRPL settlement (uses mock adapter when false) |
| `USE_LIQUID` | `false` | Enable live Liquid Network reserves (uses mock adapter when false) |
| `USE_REAL_AI` | `false` | Enable real AI providers (uses deterministic mocks when false) |
| `BACKEND_URL` | `http://localhost:3001/api` | Backend URL for the frontend proxy layer |

## Scripts

```bash
# Development
pnpm --filter @actuaryos/api dev       # Start backend
pnpm --filter @actuaryos/web dev       # Start frontend

# Testing
pnpm --filter @actuaryos/web test      # Frontend proxy tests (67 tests)
pnpm --filter @actuaryos/actuarial test # Actuarial engine tests (64 tests)
pnpm --filter @actuaryos/adapters test  # Adapter tests (29 tests)
pnpm --filter @actuaryos/ai test       # AI provider tests (15 tests)

# Database
pnpm db:generate                        # Generate Prisma client
pnpm db:migrate                         # Run migrations
pnpm db:seed                            # Seed demo data
pnpm db:studio                          # Open Prisma Studio

# Build
pnpm --filter @actuaryos/web build      # Production frontend build

# Smoke test (requires running backend)
pnpm smoke-test
```

## API Endpoints

The backend exposes 33 REST endpoints under `/api`. Key groups:

| Group | Endpoints | Description |
|---|---|---|
| Pools | `GET/POST /pools`, `GET/PATCH /pools/:id` | Create and manage insurance pools |
| Deposits | `POST /pools/:id/deposits` | Record capital deposits into pools |
| Reserves | `GET /pools/:id/reserves` | Query reserve state and snapshots |
| Quotes | `POST /quotes`, `GET /quotes/:id` | Generate actuarial pricing quotes |
| Policies | `POST /policies`, `GET /policies`, `GET /policies/:id` | Issue and query policies |
| Triggers | `POST /triggers/simulate`, `POST /triggers/ingest` | Simulate or ingest parametric trigger events |
| Claims | `POST /claims/evaluate`, `GET /claims`, `GET /claims/:id` | Evaluate and query claims |
| Payouts | `POST /payouts`, `GET /payouts/:id` | Execute and query payouts |
| Reserve Terminal | `POST /reserve-terminal/quote`, `POST /reserve-terminal/rebalance`, `GET /reserve-terminal/executions` | Liquid Network reserve operations |
| AI | `POST /ai/underwrite`, `POST /ai/reserve-memo` | AI-powered analysis |
| Wallet | `POST/GET /wallet/session` | Wallet session management |
| Dashboard | `GET /dashboard/summary` | Aggregated pool metrics |
| Audit | `GET /audit` | Event audit log |
| Health | `GET /health` | Service health check |

All responses use a standard envelope: `{ success: boolean, data?: T, error?: string, timestamp: string }`.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15, React 19, TanStack Query, Zustand, Tailwind CSS, Recharts, Framer Motion |
| Backend | Fastify, Prisma ORM, Zod validation |
| Database | PostgreSQL 16, Redis 7 |
| AI | Anthropic Claude, Google Gemini (with mock fallbacks) |
| Blockchain | XRPL (RLUSD payouts), Liquid Network (reserve deployment) |
| Testing | Vitest (175 tests across 13 test files) |
| Monorepo | pnpm workspaces, Turborepo |

## License

MIT

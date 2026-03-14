# ActuaryOS Architecture

## Overview

ActuaryOS is an AI-native actuarial platform for programmable insurance, pooled reserves, and automated payouts. Built as a monorepo using pnpm + Turborepo.

## Package Structure

```
actuaryos/
  apps/
    api/          # Fastify HTTP server (port 3001)
    web/          # Next.js frontend (port 3000)
  packages/
    config/       # Zod-validated env config + feature flags
    types/        # Shared types, enums, Zod schemas
    data/         # Prisma ORM, repositories, migrations
    actuarial/    # Pure actuarial math (zero side effects)
    ai/           # AI providers (Anthropic, Gemini, Mock)
    adapters/     # External integrations (XRPL, Liquid, Flight Data)
    core/         # Domain services (business logic orchestration)
    testing/      # Shared test fixtures and helpers
    ui/           # Shared UI components (coming soon)
```

## Key Architectural Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| ORM | Prisma | Type-safe, auto-generated client, built-in migrations |
| API | Fastify | TypeScript-first, Zod validation via type-provider |
| AI | Multi-provider | Anthropic for reasoning, Gemini for extraction |
| Blockchain | XRPL | RLUSD stablecoin, fast settlement, testnet support |
| IDs | cuid2 | URL-safe, sortable, collision-resistant |

## Dependency Flow

```
config → types → [data, actuarial, ai, adapters] → core → api
```

## Data Flow

1. **Quote Pipeline**: Input → AI Extraction → Pricing → Reserve Impact → Underwriting Memo → Quote
2. **Claims Pipeline**: Trigger → Policy Match → Claim Evaluation → AI Rationale → Payout Intent
3. **Settlement Pipeline**: Payout Intent → XRPL Transaction → Chain Confirmation → Reserve Update
4. **Reserve Pipeline**: Deposit → Reserve Update → Snapshot → Stress Test → Solvency Check

## Feature Flags

All external integrations are feature-flagged for safe demo/CI operation:
- `USE_XRPL`: Real XRPL testnet transactions vs mock
- `USE_LIQUID`: Real Liquid SDK vs mock
- `USE_REAL_AI`: Real AI providers vs fixture responses

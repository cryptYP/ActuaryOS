# gethr Platform — System Architecture Document

**Version:** 1.0
**Date:** 2026-03-09
**Owner:** Ashmit Sethi (ashmit@berkeley.edu)

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Repository Layout](#2-repository-layout)
3. [Backend Architecture](#3-backend-architecture)
4. [Database Schema](#4-database-schema)
5. [API Endpoint Reference](#5-api-endpoint-reference)
6. [Services Layer](#6-services-layer)
7. [Admin Panel](#7-admin-panel)
8. [Mobile App](#8-mobile-app)
9. [Website](#9-website)
10. [Shared Packages](#10-shared-packages)
11. [Infrastructure](#11-infrastructure)
12. [Security Architecture](#12-security-architecture)
13. [Payment Flow](#13-payment-flow)
14. [Compliance System](#14-compliance-system)
15. [Credit and Collateral System](#15-credit-and-collateral-system)
16. [Test Architecture](#16-test-architecture)
17. [Environment and Configuration](#17-environment-and-configuration)
18. [Design Patterns](#18-design-patterns)
19. [Build Prompt History](#19-build-prompt-history)
20. [Security & Performance Hardening](#20-security--performance-hardening-session--2026-03-10)
21. [NFC Tap-to-Pay MVP Build](#21-nfc-tap-to-pay-mvp-build-session--2026-03-10)
22. [Stablecoin Flash Lending & Collateral Management](#22-stablecoin-flash-lending--collateral-management)
23. [E2E Integration & Schema Fixes](#23-e2e-integration--schema-fixes-session--2026-03-10)

---

## 1. System Overview

gethr is a card-first fintech platform. The card is the front door; the backend is the product. It combines payments across cash, crypto (stablecoins), and stocks/alternative assets using flash LTV (loan-to-value) ratios. When a user taps their card, the platform instantly calculates available spending power from cash balances, crypto collateral, and asset positions, then authorizes or declines in real time.

### ASCII Architecture Diagram

```
                              +-------------------+
                              |   gethr Website   |
                              |  (React / Vite)   |
                              |   Port 5173       |
                              +--------+----------+
                                       |
                                       | waitlist API
                                       v
+-------------------+         +-------------------+         +-------------------+
|   gethr Mobile    |-------->|   gethr Backend   |<--------|   Admin Panel     |
|  (Expo / React    |  REST   |   (FastAPI)       |  REST   |  (Next.js 14)    |
|   Native)         |  JWT    |   Port 8001       |  JWT    |   Port 3001      |
|   Port 8081       |         +--------+----------+         +-------------------+
+-------------------+                  |
                                       |
                    +------------------+------------------+
                    |                  |                  |
                    v                  v                  v
            +-------+------+  +-------+------+  +-------+------+
            |  Supabase    |  |    Redis     |  | External APIs |
            |  Postgres    |  |  (Upstash)   |  |               |
            |  + Auth      |  | Cache/Rates  |  | Plaid, Stripe |
            |  41+ tables  |  +--------------+  | Circle, CG    |
            +--------------+                    | SendGrid      |
                                                +---------------+
```

### Core Concepts

- **Double-entry ledger**: Every monetary movement produces balanced journal entries (debits = credits)
- **Flash LTV**: Real-time collateralization — asset-backed spending power computed at card-tap time
- **Standard API envelope**: All responses use `{"ok", "data", "error", "meta", "ui"}`
- **6-state button model**: idle, loading, success, disabled, retry, error — signaled from backend to frontend
- **Card-first**: Payment authorization is the primary product flow; everything else supports it

---

## 2. Repository Layout

Root: `/Users/ashmitsethi/Desktop/gethrapps/`

```
gethrapps/
+-- Backend/                         # Monorepo root (npm workspaces)
|   +-- api/                         # FastAPI backend (Python 3.12)
|   |   +-- app/
|   |   |   +-- config.py            # Pydantic settings from env vars
|   |   |   +-- database.py          # SQLAlchemy async engine (optional direct DB)
|   |   |   +-- dependencies.py      # FastAPI Depends() — auth, roles, idempotency
|   |   |   +-- integrations/        # External provider clients
|   |   |   |   +-- plaid_client.py
|   |   |   |   +-- stripe_issuing.py
|   |   |   |   +-- circle_client.py
|   |   |   |   +-- coingecko_client.py
|   |   |   |   +-- sendgrid_client.py
|   |   |   |   +-- redis_client.py
|   |   |   |   +-- supabase_client.py
|   |   |   |   +-- compliance/
|   |   |   |       +-- base.py       # KYCProvider, AMLProvider, SanctionsProvider ABCs
|   |   |   |       +-- stub_provider.py
|   |   |   +-- middleware/
|   |   |   |   +-- auth.py           # JWTMiddleware (global)
|   |   |   |   +-- cors.py           # CORS configuration
|   |   |   |   +-- logging.py        # RequestLoggingMiddleware + structlog config
|   |   |   |   +-- rate_limit.py     # slowapi rate limiter (Redis or memory)
|   |   |   +-- models/               # Pydantic request/response schemas
|   |   |   |   +-- common.py         # Envelope, ButtonState, FrontendHint, ok(), fail()
|   |   |   |   +-- user.py           # SignupRequest, LoginRequest, ProfileUpdate, roles
|   |   |   |   +-- card.py           # CardCreateRequest, CardControlsUpdate, CardStatus
|   |   |   |   +-- account.py        # AccountCreate, FinancialConnectionCreate
|   |   |   |   +-- transaction.py    # AuthorizationRequest, ClearingRequest, ReversalRequest
|   |   |   |   +-- ledger.py         # ActivateOfferRequest, RedeemRequest
|   |   |   |   +-- wallet.py         # LinkWalletRequest, SupportedAssetConfig
|   |   |   |   +-- payment.py        # DisputeRequest, WebhookAuth/Clearing/ReversalRequest
|   |   |   |   +-- credit.py         # RepaymentCreateRequest
|   |   |   |   +-- compliance.py     # KYCSubmitRequest, AMLCheckRequest, FraudFlagRequest
|   |   |   +-- routers/              # 17 router modules
|   |   |   |   +-- health.py
|   |   |   |   +-- auth.py
|   |   |   |   +-- users.py
|   |   |   |   +-- cards.py
|   |   |   |   +-- accounts.py
|   |   |   |   +-- transactions.py
|   |   |   |   +-- payments.py
|   |   |   |   +-- rewards.py
|   |   |   |   +-- support.py
|   |   |   |   +-- wallets.py
|   |   |   |   +-- credit.py
|   |   |   |   +-- webhooks.py
|   |   |   |   +-- notifications.py
|   |   |   |   +-- compliance.py
|   |   |   |   +-- admin.py
|   |   |   |   +-- website.py
|   |   |   +-- services/             # 19 service modules
|   |   |   +-- utils/
|   |   |       +-- errors.py         # Custom exception hierarchy + handlers
|   |   |       +-- crypto.py         # Field encryption utilities
|   |   |       +-- validators.py     # Shared validation functions
|   |   |       +-- idempotency.py    # Idempotency key management
|   |   +-- main.py                   # create_app() factory, lifespan, Sentry init
|   |   +-- tests/                    # 24 test files
|   +-- apps/
|   |   +-- admin/                    # Next.js 14 admin panel
|   |       +-- src/
|   |           +-- app/              # App Router pages
|   |           +-- components/       # Shared UI components
|   |           +-- lib/              # API client, auth, utils
|   |           +-- types/            # TypeScript types
|   +-- packages/
|   |   +-- types/                    # @gethr/types — shared TypeScript types
|   |   +-- config/                   # @gethr/config — constants + endpoints
|   |   +-- logging/                  # @gethr/logging — structured logger + PII sanitizer
|   +-- infra/
|   |   +-- docker/
|   |   |   +-- docker-compose.yml
|   |   |   +-- docker-compose.test.yml
|   |   |   +-- api.Dockerfile
|   |   +-- cloud-run/
|   |   |   +-- service.yaml          # Cloud Run Knative config
|   |   +-- supabase/
|   |   |   +-- migrations/           # 7 SQL migrations (001-007)
|   |   +-- vercel/                   # Security headers config
|   |   +-- scripts/
|   |       +-- rollback.sh           # Cloud Run revision rollback
|   +-- .github/
|   |   +-- workflows/
|   |       +-- api-ci.yml
|   |       +-- admin-ci.yml
|   |       +-- website-ci.yml
|   |       +-- deploy-api.yml
|   |       +-- deploy-admin.yml
|   |       +-- deploy-website.yml
|   +-- docs/                          # 13 architecture docs
|   +-- scripts/
|   +-- package.json                   # npm workspaces root
|
+-- gethrapp/                          # Expo/React Native mobile app
|   +-- app/                           # Expo Router file-based routing
|   |   +-- (auth)/                    # Login, verify screens
|   |   +-- (onboarding)/             # 4-step onboarding flow
|   |   +-- (tabs)/                   # 6 main tabs
|   |   +-- wallet/                   # Wallet screens
|   |   +-- repayment/                # Repayment screens
|   |   +-- transaction/              # Transaction detail
|   |   +-- account/                  # Account detail
|   |   +-- support/                  # Support screens
|   |   +-- automation/               # Routing rules
|   |   +-- offers/                   # Offer detail
|   +-- components/                   # Shared UI components
|   |   +-- ui/                       # Design system primitives
|   +-- hooks/                        # 13 data hooks (TanStack Query)
|   +-- stores/                       # 4 Zustand stores
|   +-- lib/                          # Core utilities
|       +-- api.ts                    # Centralized API client
|       +-- secureStorage.ts          # Keychain/EncryptedSharedPreferences
|       +-- network.ts               # NetInfo + health ping
|       +-- queryClient.ts           # TanStack Query configuration
|       +-- supabase.ts              # Legacy Supabase client
|       +-- theme.ts                 # Design tokens
|
+-- gethrmain/                         # React/Vite marketing website
    +-- src/
        +-- pages/                     # 8 pages
        +-- store/                     # Zustand stores
        +-- lib/sim/                   # Payment simulation engine
        +-- __tests__/                 # 4 test suites
```

---

## 3. Backend Architecture

### Application Factory (main.py)

The backend uses FastAPI with an application factory pattern:

```
create_app() -> FastAPI
  1. Load Settings (pydantic-settings from .env)
  2. Add CORS middleware
  3. Add RequestLoggingMiddleware (structlog)
  4. Add JWTMiddleware (global token verification)
  5. Attach slowapi rate limiter
  6. Register exception handlers (standard envelope)
  7. Include 17+ routers
```

### Lifespan Events

- **Startup**: validate secrets, init Sentry, warm Redis connection
- **Shutdown**: close Redis, dispose SQLAlchemy engine

### Sentry Integration

```python
sentry_sdk.init(
    dsn=settings.sentry_dsn,
    environment=settings.app_env,
    traces_sample_rate=0.1,    # 10% trace sampling
    profiles_sample_rate=0.1,
    integrations=[StarletteIntegration, FastApiIntegration],
    send_default_pii=False,
)
```

### Startup Secret Validation

Required (fatal if missing):
- `SUPABASE_URL`
- `JWT_SECRET_KEY` (must be >= 32 chars in production)

Optional (warning if missing):
- `SUPABASE_SERVICE_KEY`
- `REDIS_URL`
- `FIELD_ENCRYPTION_KEY`
- `SENTRY_DSN`

### Middleware Stack (outermost first)

1. **CORS** — configurable origins, exposes X-Request-Id and X-RateLimit-Remaining
2. **RequestLoggingMiddleware** — structlog with request_id, timing, status
3. **JWTMiddleware** — verifies Bearer token, attaches claims to `request.state`

Public paths that bypass JWT:
- `/health`, `/health/ready`, `/health/dependencies`
- `/docs`, `/openapi.json`, `/redoc`
- `/api/v1/auth/login`, `/api/v1/auth/signup`, `/api/v1/auth/refresh`, `/api/v1/auth/verify-email`
- `/api/v1/waitlist`
- `/api/v1/webhooks/compliance`

### Rate Limiting

- Engine: slowapi with fixed-window strategy
- Default: 200 requests/minute per user (or IP if unauthenticated)
- Storage: Redis when available, in-memory fallback
- Key function: `user:{user_id}` for authenticated, IP for anonymous
- Exceeded response includes `ui.button_state: "retry"` with 60s hint

### Authentication and Authorization

**Dual-layer auth:**
1. **Supabase Auth** — user registration/login via Supabase (anon key for client, service key for admin ops)
2. **Backend JWT** — issued by the backend after Supabase auth, used for all API calls

**JWT Claims:**
- `sub`: user ID
- `role`: user/admin/support/ops
- `type`: access/refresh
- `exp`: expiration timestamp

**Dependency Injection:**
- `get_current_user()` — extracts JWT claims
- `get_current_user_id()` — returns `sub` claim
- `get_current_user_role()` — returns role
- `require_admin()` — 403 if not admin
- `require_ops_or_above()` — 403 if not ops or admin
- `require_support_or_above()` — 403 if not support, ops, or admin
- `require_permission(permission)` — factory for granular permission checks
- `get_idempotency_key()` — required header for mutations
- `get_optional_idempotency_key()` — optional for non-critical mutations
- `get_client_ip()` — respects X-Forwarded-For
- `get_request_id()` — from X-Request-Id header or generated UUID

**Role Permission Matrix:**

| Role    | Permissions |
|---------|------------|
| user    | read/write own profile, cards, transactions, accounts, rewards, notifications, support tickets |
| support | read all users, transactions, support tickets, cards |
| ops     | all of support + read ledger, compliance, risk scores |
| admin   | all of ops + write all users/cards/ledger/compliance, read audit log, manage roles |

### Data Access Layer

**Primary:** Supabase REST client (`SupabaseRepository`)
- `select()`, `select_one()`, `insert()`, `update()`, `delete()`, `count()`
- Uses service role key (bypasses RLS)

**Optional:** Direct Postgres via SQLAlchemy async
- Only when `DATABASE_URL` is set
- Used for performance-critical paths (ledger writes, complex queries)
- Pool: 20 connections, 10 overflow, pre-ping, 300s recycle

**Two Supabase clients:**
- `get_supabase()` — service role (admin operations, bypasses RLS)
- `get_supabase_anon()` — anon key (client auth flows)

### Error Handling

All errors produce the standard envelope:

```json
{
  "ok": false,
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "retryable": false,
    "details": {"errors": [...]}
  },
  "meta": {"request_id": "..."}
}
```

**Error Hierarchy:**

| Class                      | HTTP | Code                   | Retryable |
|---------------------------|------|------------------------|-----------|
| AppError (base)           | 500  | INTERNAL_ERROR         | false     |
| AuthenticationError       | 401  | UNAUTHORIZED           | false     |
| ForbiddenError            | 403  | FORBIDDEN              | false     |
| NotFoundError             | 404  | NOT_FOUND              | false     |
| ConflictError             | 409  | CONFLICT               | false     |
| ValidationError           | 422  | VALIDATION_ERROR       | false     |
| RateLimitError            | 429  | RATE_LIMITED           | true      |
| PaymentDeclinedError      | 402  | PAYMENT_DECLINED       | false     |
| InsufficientFundsError    | 402  | INSUFFICIENT_FUNDS     | false     |
| IdempotencyConflictError  | 409  | IDEMPOTENCY_CONFLICT   | false     |
| ExternalServiceError      | 502  | EXTERNAL_SERVICE_ERROR | true      |
| DependencyUnavailableError| 503  | DEPENDENCY_UNAVAILABLE | true      |
| DependencyTimeoutError    | 503  | DEPENDENCY_TIMEOUT     | true      |

---

## 4. Database Schema

**Database:** Supabase managed Postgres (project: `kuoigwhckffrcbqbqcqt.supabase.co`)
**Migrations:** 7 SQL files in `Backend/infra/supabase/migrations/`
**Total Tables:** 41+

### Migration 001: Initial Schema (5 tables)

**profiles**
| Column | Type | Notes |
|--------|------|-------|
| user_id | uuid PK | FK -> auth.users(id) ON DELETE CASCADE |
| full_name | text | |
| country | text | |
| preferred_currency | text | DEFAULT 'USD' |
| onboarding_complete | boolean | DEFAULT false |
| created_at | timestamptz | DEFAULT now() |
| updated_at | timestamptz | DEFAULT now() |

**financial_connections**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | gen_random_uuid() |
| user_id | uuid FK | -> auth.users(id) |
| connection_type | text NOT NULL | plaid, circle, manual |
| provider_token | text | |
| provider_id | text | |
| institution_name | text | |
| institution_id | text | |
| status | text NOT NULL | DEFAULT 'active' (active, disconnected, requires_reauth, error) |
| last_synced_at | timestamptz | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

**accounts**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK | |
| connection_id | uuid FK | -> financial_connections(id) |
| account_type | text NOT NULL | checking, savings, wallet, crypto |
| name | text NOT NULL | |
| mask | text | |
| balance | numeric | DEFAULT 0 |
| available_balance | numeric | DEFAULT 0 |
| currency | text | DEFAULT 'USD' |
| is_default | boolean | DEFAULT false |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

**cards**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK | |
| stripe_card_id | text UNIQUE | |
| status | text NOT NULL | DEFAULT 'pending' (pending, active, frozen, cancelled, expired) |
| last_four | text NOT NULL | |
| brand | text NOT NULL | DEFAULT 'visa' |
| exp_month | int NOT NULL | |
| exp_year | int NOT NULL | |
| controls | jsonb NOT NULL | single_transaction_limit, daily_limit, monthly_limit, allowed/blocked_categories, atm/international/ecommerce_enabled |
| currency | text | DEFAULT 'USD' |
| nickname | text | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

**transactions**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK | |
| card_id | uuid FK | |
| account_id | uuid FK | |
| status | text NOT NULL | DEFAULT 'pending' (pending, authorized, settled, declined, reversed, refunded, failed) |
| type | text NOT NULL | card_purchase, card_refund, bank_transfer, crypto_buy, crypto_sell, peer_transfer, reward_redemption, fee |
| amount | numeric NOT NULL | |
| currency | text | DEFAULT 'USD' |
| merchant | jsonb | |
| description | text | |
| external_id | text | |
| authorized_amount | numeric | |
| settled_amount | numeric | |
| reward_amount | numeric | DEFAULT 0 |
| fee_amount | numeric | DEFAULT 0 |
| authorized_at | timestamptz | |
| settled_at | timestamptz | |
| authorization_id | uuid FK | Added in migration 004 |
| journal_id | uuid FK | Added in migration 004 |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

RLS: All 5 tables have RLS enabled with select/insert/update own policies using `auth.uid()`.

### Migration 002: Ledger Tables (6 tables)

**ledger_entries** (v1 — superseded by v2 in migration 004)
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| transaction_id | uuid FK | |
| account_type | text NOT NULL | user_wallet, user_bank, user_crypto, platform_reserve, platform_revenue, merchant_payable |
| user_id | uuid FK | |
| entry_type | text NOT NULL | authorization_hold, settlement, reversal, refund, reward_earn, reward_redeem, fee |
| debit | numeric | DEFAULT 0, >= 0 |
| credit | numeric | DEFAULT 0, >= 0 |
| currency | text | DEFAULT 'USD' |
| balance_after | numeric NOT NULL | |
| idempotency_key | text UNIQUE | |
| metadata | jsonb | |
| created_at | timestamptz | |

Constraints: debit >= 0, credit >= 0, debit > 0 OR credit > 0

**audit_log**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| actor_id | uuid NOT NULL | |
| actor_type | text NOT NULL | user, admin, system |
| action | text NOT NULL | |
| resource_type | text NOT NULL | |
| resource_id | text | |
| details | jsonb | |
| ip_address | inet | |
| created_at | timestamptz | |

**kyc_records**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK | |
| status | text NOT NULL | DEFAULT 'pending' (pending, approved, rejected, needs_review, expired, manual_review) |
| provider | text | |
| provider_ref | text | |
| checks | jsonb | |
| provider_case_id | text | Added in migration 007 |
| provider_status | text | Added in migration 007 |
| reason_codes | jsonb | Added in migration 007 |
| risk_level | text | Added in migration 007 (unknown, low, medium, high, critical) |
| document_type | text | Added in migration 007 |
| country | text | Added in migration 007 |
| review_notes | text | Added in migration 007 |
| expires_at | timestamptz | Added in migration 007 |
| submitted_at | timestamptz | DEFAULT now() |
| reviewed_at | timestamptz | |
| reviewed_by | uuid | |
| updated_at | timestamptz | Added in migration 007 |

**risk_scores**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK | |
| transaction_id | uuid FK | |
| score | numeric NOT NULL | CHECK 0-100 |
| factors | jsonb | |
| decision | text NOT NULL | approve, decline, review |
| created_at | timestamptz | |

**admin_users**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| email | text UNIQUE NOT NULL | |
| name | text NOT NULL | |
| role | text NOT NULL | DEFAULT 'viewer' (viewer, operator, admin, super_admin) |
| password_hash | text NOT NULL | |
| mfa_enabled | boolean | DEFAULT false |
| last_login | timestamptz | |
| created_at | timestamptz | |

**idempotency_keys**
| Column | Type | Notes |
|--------|------|-------|
| key | text PK | |
| user_id | uuid NOT NULL | |
| endpoint | text NOT NULL | |
| request_hash | text NOT NULL | |
| response_code | int | |
| response_body | jsonb | |
| created_at | timestamptz | |
| expires_at | timestamptz | DEFAULT now() + 24 hours |

### Migration 003: Expand Profiles

Added columns to `profiles`:
- `phone` text
- `auth_provider` text DEFAULT 'email' (email, google, apple)
- `role` text DEFAULT 'user' (user, admin, support, ops)
- `account_status` text DEFAULT 'active' (active, suspended, pending_verification, closed)
- `kyc_status` text DEFAULT 'not_started' (not_started, pending, approved, rejected, needs_review)
- `last_login_at` timestamptz
- `metadata` jsonb DEFAULT '{}'

### Migration 004: Financial Schema (18 tables)

**ledger_accounts** (Chart of Accounts)
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| code | text UNIQUE NOT NULL | e.g. 'user:cash:USER_ID', 'platform:settlement' |
| name | text NOT NULL | |
| account_class | text NOT NULL | asset, liability, equity, revenue, expense |
| account_type | text NOT NULL | user_cash, user_crypto, user_receivable, user_asset_value, platform_settlement, platform_reserve, platform_auth_hold, platform_collateral, platform_fee_revenue, platform_bad_debt, provider_settlement |
| owner_id | uuid | NULL for platform accounts |
| currency | text NOT NULL | DEFAULT 'USD' |
| balance | numeric NOT NULL | DEFAULT 0 |
| is_system | boolean | DEFAULT false |
| status | text NOT NULL | DEFAULT 'active' (active, frozen, closed) |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

Seed data: 8 platform accounts (settlement, reserve, auth_hold, collateral, fee_revenue, bad_debt, stripe_settlement, circle_settlement)

**ledger_journals** (Transaction groups)
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| journal_type | text NOT NULL | auth_hold, auth_release, clearing, settlement, credit_draw, repayment, collateral_reserve, collateral_release, fee, reversal, write_off, adjustment, funding, withdrawal |
| reference_type | text | payment_authorization, payment_clearing, credit_position, etc. |
| reference_id | uuid | |
| description | text | |
| idempotency_key | text UNIQUE | Prevents double-posting |
| status | text NOT NULL | DEFAULT 'posted' (posted, reversed, voided) |
| posted_at | timestamptz | |
| reversed_at | timestamptz | |
| created_at | timestamptz | |
| metadata | jsonb | |

**ledger_entries_v2** (Proper double-entry)
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| journal_id | uuid FK NOT NULL | -> ledger_journals(id) |
| account_id | uuid FK NOT NULL | -> ledger_accounts(id) |
| side | text NOT NULL | debit or credit |
| amount | numeric NOT NULL | CHECK > 0 |
| currency | text NOT NULL | DEFAULT 'USD' |
| balance_after | numeric NOT NULL | Running balance on account |
| memo | text | |
| created_at | timestamptz | |

**payment_authorizations**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| card_id | uuid FK NOT NULL | |
| amount | numeric NOT NULL | CHECK > 0 |
| currency | text NOT NULL | DEFAULT 'USD' |
| merchant_name | text | |
| merchant_category_code | text | |
| merchant_id | text | |
| status | text NOT NULL | DEFAULT 'pending' (pending, approved, declined, cleared, voided, expired) |
| decline_reason | text | |
| risk_score | numeric | |
| risk_decision | text | approve, decline, review |
| journal_id | uuid FK | |
| provider_ref | text | |
| idempotency_key | text UNIQUE | |
| authorized_at | timestamptz | |
| expires_at | timestamptz | 7-day default |
| expired_at | timestamptz | Added migration 005 |
| disputed_at | timestamptz | Added migration 005 |
| dispute_reason | text | Added migration 005 |
| reversal_reason | text | Added migration 005 |
| reversed_at | timestamptz | Added migration 005 |
| decision_trail | jsonb | Added migration 005 |
| cleared_at | timestamptz | |
| voided_at | timestamptz | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

**payment_clearing_events**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| authorization_id | uuid FK NOT NULL | |
| user_id | uuid FK NOT NULL | |
| transaction_id | uuid FK | |
| authorized_amount | numeric NOT NULL | |
| cleared_amount | numeric NOT NULL | |
| currency | text NOT NULL | |
| journal_id | uuid FK | |
| provider_ref | text | |
| clearing_type | text NOT NULL | DEFAULT 'full' (full, partial, reversal) |
| cleared_at | timestamptz | |
| created_at | timestamptz | |
| metadata | jsonb | |

**linked_bank_accounts**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| connection_id | uuid FK | |
| provider | text NOT NULL | DEFAULT 'plaid' (plaid, manual, stripe_ach) |
| provider_account_id | text | |
| institution_name | text | |
| institution_id | text | |
| account_name | text | |
| account_type | text NOT NULL | checking, savings |
| account_subtype | text | |
| mask | text | |
| routing_number_masked | text | |
| currency | text | DEFAULT 'USD' |
| balance | numeric | DEFAULT 0 |
| available_balance | numeric | DEFAULT 0 |
| status | text NOT NULL | DEFAULT 'active' (active, disconnected, requires_reauth, closed) |
| verified | boolean | DEFAULT false |
| last_synced_at | timestamptz | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

**linked_wallets** (crypto)
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| provider | text NOT NULL | DEFAULT 'circle' (circle, self_custody, coinbase) |
| provider_wallet_id | text | |
| wallet_address | text | |
| blockchain | text | ethereum, solana, polygon, base |
| wallet_type | text NOT NULL | DEFAULT 'custodial' (custodial, self_custody) |
| label | text | |
| currency | text | DEFAULT 'USDC' |
| balance | numeric | DEFAULT 0 |
| status | text NOT NULL | DEFAULT 'active' (active, disconnected, frozen, closed) |
| verified | boolean | DEFAULT false |
| last_synced_at | timestamptz | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

**asset_positions**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| asset_type | text NOT NULL | stock, crypto, etf, stablecoin, alt |
| asset_symbol | text NOT NULL | BTC, ETH, AAPL, etc. |
| asset_name | text | |
| quantity | numeric NOT NULL | DEFAULT 0, CHECK >= 0 |
| cost_basis | numeric | DEFAULT 0 |
| current_price | numeric | DEFAULT 0 |
| current_value | numeric GENERATED | quantity * current_price (STORED) |
| ltv_eligible | boolean | DEFAULT true |
| ltv_ratio | numeric | DEFAULT 0.5, CHECK 0-1 |
| provider | text | |
| provider_position_id | text | |
| status | text NOT NULL | DEFAULT 'active' (active, sold, transferred) |
| last_priced_at | timestamptz | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

**asset_price_snapshots**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| asset_symbol | text NOT NULL | |
| price | numeric NOT NULL | |
| currency | text NOT NULL | DEFAULT 'USD' |
| source | text NOT NULL | coingecko, alpaca, manual |
| snapshot_at | timestamptz NOT NULL | |
| created_at | timestamptz | |

UNIQUE index on (asset_symbol, snapshot_at, source)

**spending_power_snapshots**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| cash_balance | numeric NOT NULL | DEFAULT 0 |
| crypto_balance | numeric NOT NULL | DEFAULT 0 |
| asset_ltv_value | numeric NOT NULL | DEFAULT 0 |
| outstanding_debt | numeric NOT NULL | DEFAULT 0 |
| pending_auth_holds | numeric NOT NULL | DEFAULT 0 |
| total_spending_power | numeric GENERATED | cash + crypto + asset_ltv_value - debt - holds (STORED) |
| computed_at | timestamptz | |
| created_at | timestamptz | |

**credit_positions**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| authorization_id | uuid FK | |
| original_amount | numeric NOT NULL | CHECK > 0 |
| outstanding_amount | numeric NOT NULL | CHECK >= 0 |
| currency | text NOT NULL | DEFAULT 'USD' |
| interest_rate | numeric | DEFAULT 0 (APR as decimal) |
| accrued_interest | numeric | DEFAULT 0 |
| collateral_value | numeric | DEFAULT 0 |
| ltv_at_open | numeric | |
| status | text NOT NULL | DEFAULT 'active' (active, repaid, defaulted, written_off) |
| opened_at | timestamptz | |
| due_at | timestamptz | |
| closed_at | timestamptz | |
| journal_id | uuid FK | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

**repayments**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| credit_position_id | uuid FK NOT NULL | |
| user_id | uuid FK NOT NULL | |
| amount | numeric NOT NULL | CHECK > 0 |
| currency | text NOT NULL | DEFAULT 'USD' |
| source_type | text NOT NULL | cash, crypto, bank_transfer, auto_liquidation |
| source_account_id | uuid | |
| journal_id | uuid FK | |
| status | text NOT NULL | DEFAULT 'completed' (pending, completed, failed, reversed) |
| idempotency_key | text UNIQUE | |
| repaid_at | timestamptz | |
| created_at | timestamptz | |
| metadata | jsonb | |

**collateral_reservations**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| credit_position_id | uuid FK NOT NULL | |
| asset_position_id | uuid FK NOT NULL | |
| asset_symbol | text NOT NULL | |
| quantity_reserved | numeric NOT NULL | CHECK > 0 |
| value_at_reservation | numeric NOT NULL | |
| current_value | numeric | DEFAULT 0 |
| ltv_ratio | numeric NOT NULL | CHECK > 0 AND <= 1 |
| status | text NOT NULL | DEFAULT 'active' (active, released, liquidated, partially_liquidated) |
| journal_id | uuid FK | |
| reserved_at | timestamptz | |
| released_at | timestamptz | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

**collateral_events**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| reservation_id | uuid FK NOT NULL | |
| user_id | uuid FK NOT NULL | |
| event_type | text NOT NULL | reserved, margin_call, partial_liquidation, liquidation, released, revalued |
| amount | numeric | |
| quantity | numeric | |
| ltv_before | numeric | |
| ltv_after | numeric | |
| journal_id | uuid FK | |
| details | jsonb | |
| created_at | timestamptz | |

**webhook_events**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| provider | text NOT NULL | stripe, circle, plaid, coinbase |
| provider_event_id | text NOT NULL | |
| event_type | text NOT NULL | |
| payload | jsonb NOT NULL | |
| status | text NOT NULL | DEFAULT 'received' (received, processing, processed, failed, skipped) |
| error_message | text | |
| attempts | int | DEFAULT 0 |
| processed_at | timestamptz | |
| created_at | timestamptz | |

UNIQUE index on (provider, provider_event_id)

**provider_connections**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| provider | text NOT NULL | plaid, stripe, circle, coinbase, alpaca |
| provider_user_id | text | |
| access_token_encrypted | text | |
| refresh_token_encrypted | text | |
| token_expires_at | timestamptz | |
| scopes | text[] | |
| status | text NOT NULL | DEFAULT 'active' (active, expired, revoked, error) |
| error_code | text | |
| last_used_at | timestamptz | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

UNIQUE index on (user_id, provider, provider_user_id)

**admin_roles**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| name | text UNIQUE NOT NULL | super_admin, admin, ops, support, viewer |
| description | text | |
| permissions | text[] NOT NULL | Array of permission strings |
| is_system | boolean | DEFAULT false |
| created_at | timestamptz | |
| updated_at | timestamptz | |

Seed: 5 roles (super_admin, admin, ops, support, viewer) with predefined permission arrays

**support_cases**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| assigned_to | uuid | |
| category | text NOT NULL | transaction_dispute, account_issue, card_issue, general, fraud |
| priority | text NOT NULL | DEFAULT 'medium' (low, medium, high, critical) |
| status | text NOT NULL | DEFAULT 'open' (open, in_progress, waiting_user, waiting_provider, resolved, closed) |
| subject | text NOT NULL | |
| description | text | |
| related_transaction_id | uuid FK | |
| related_card_id | uuid FK | |
| resolution | text | |
| resolved_at | timestamptz | |
| created_at | timestamptz | |
| updated_at | timestamptz | |
| metadata | jsonb | |

### Migration 005: Payment Engine Enhancements

Added to `payment_authorizations`: expires_at, expired_at, disputed_at, dispute_reason, reversal_reason, reversed_at, decision_trail (jsonb)

Added to `profiles`: `compliance_status` text DEFAULT 'clear' (clear, under_review, blocked, frozen)

Added 8 performance indexes for authorization lookups, clearing, webhooks, and card queries.

### Migration 006: Waitlist (1 table)

**waitlist_entries**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| email | text NOT NULL UNIQUE | |
| source | text | DEFAULT 'website' (hero, section, modal, referral) |
| referral_code | text | |
| referred_by | uuid FK | Self-referencing |
| ip_hash | text | SHA-256 of IP |
| user_agent | text | |
| metadata | jsonb | |
| status | text NOT NULL | DEFAULT 'pending' (pending, invited, converted) |
| created_at | timestamptz | |
| updated_at | timestamptz | |

### Migration 007: Compliance V2 (3 new tables + expanded kyc_records)

**compliance_cases**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| case_type | text NOT NULL | kyc_review, aml_alert, sanctions_hit, fraud_flag, manual_review |
| status | text NOT NULL | DEFAULT 'open' (open, under_review, resolved, escalated) |
| severity | text NOT NULL | DEFAULT 'medium' (low, medium, high, critical) |
| source | text NOT NULL | DEFAULT 'system' (provider, system, admin, webhook) |
| provider | text | |
| provider_case_id | text | |
| summary | text NOT NULL | |
| details | jsonb | |
| assigned_to | uuid | |
| resolved_at | timestamptz | |
| resolved_by | uuid | |
| resolution | text | |
| created_at | timestamptz | |
| updated_at | timestamptz | |

**compliance_events**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| case_id | uuid FK NOT NULL | |
| event_type | text NOT NULL | status_change, note_added, assigned, escalated, provider_update, flag_added, flag_resolved |
| actor_id | uuid | |
| actor_type | text NOT NULL | DEFAULT 'system' (user, admin, support, ops, system, provider) |
| old_status | text | |
| new_status | text | |
| details | jsonb | |
| created_at | timestamptz | |

**fraud_flags**
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| user_id | uuid FK NOT NULL | |
| flag_type | text NOT NULL | device_anomaly, velocity, location, identity_mismatch, chargeback_pattern, sanctions_match, aml_alert, manual |
| severity | text NOT NULL | DEFAULT 'medium' (low, medium, high, critical) |
| source | text NOT NULL | DEFAULT 'system' (system, provider, admin) |
| reason | text | |
| details | jsonb | |
| resolved | boolean NOT NULL | DEFAULT false |
| resolved_at | timestamptz | |
| resolved_by | uuid | |
| resolution_notes | text | |
| created_at | timestamptz | |

### Row-Level Security Summary

| Table | RLS Policy |
|-------|-----------|
| profiles, financial_connections, accounts, cards, transactions | Users can SELECT/UPDATE/INSERT own rows (auth.uid() = user_id) |
| ledger_entries, ledger_accounts, ledger_journals, ledger_entries_v2 | Deny all (service role only) |
| audit_log, risk_scores, admin_users, idempotency_keys | Deny all (service role only) |
| payment_authorizations, linked_bank_accounts, linked_wallets, asset_positions, support_cases | Users can SELECT own rows |
| payment_clearing_events, credit_positions, repayments, collateral_*, webhook_events | Deny all (service role only) |
| compliance_cases, compliance_events, fraud_flags | Deny all (service role only) |
| waitlist_entries | No public access (service role only) |

---

## 5. API Endpoint Reference

All endpoints return the standard envelope: `{"ok", "data", "error", "meta", "ui?"}`.
Base prefix: `/api/v1` (except health endpoints).

### Health Endpoints (no auth)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Liveness probe — always 200 if running |
| GET | `/health/ready` | Readiness probe — checks Supabase, optionally Postgres |
| GET | `/health/dependencies` | Full dependency matrix with latency (Supabase, Postgres, Redis, Plaid, Stripe, Circle) |

### Auth Endpoints (prefix: `/api/v1/auth`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/signup` | No | Create account. Requires Idempotency-Key. |
| POST | `/auth/login` | No | Authenticate, receive access + refresh tokens |
| POST | `/auth/logout` | Yes | Invalidate session/refresh token |
| POST | `/auth/refresh` | No | Exchange refresh token for new access token |
| GET | `/auth/me` | Yes | Get authenticated user's profile and role |
| POST | `/auth/verify-email` | No | Verify email with token |

### User Endpoints (prefix: `/api/v1/users`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/users/profile` | Yes | Get own profile |
| PATCH | `/users/profile` | Yes | Update own profile. Idempotency-Key required. |
| POST | `/users/onboarding` | Yes | Complete onboarding. Idempotency-Key required. |

### Card Endpoints (prefix: `/api/v1/cards`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/cards` | Yes | List all cards for user |
| POST | `/cards` | Yes | Create virtual/physical card. Idempotency-Key required. |
| GET | `/cards/{card_id}` | Yes | Get specific card |
| POST | `/cards/{card_id}/freeze` | Yes | Freeze card. Idempotency-Key required. |
| POST | `/cards/{card_id}/unfreeze` | Yes | Unfreeze card. Idempotency-Key required. |
| POST | `/cards/{card_id}/cancel` | Yes | Cancel card permanently. Idempotency-Key required. |
| GET | `/cards/controls/me` | Yes | Get card controls |
| PATCH | `/cards/controls/me` | Yes | Update card controls. Idempotency-Key required. |

### Account Endpoints (prefix: `/api/v1/accounts`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/accounts` | Yes | List accounts (optional ?connection_id filter) |
| GET | `/accounts/{account_id}` | Yes | Get specific account |
| GET | `/accounts/connections` | Yes | List financial connections |
| POST | `/accounts/connections` | Yes | Create financial connection. Idempotency-Key required. |
| POST | `/accounts/connections/link-token` | Yes | Generate Plaid Link token |
| POST | `/accounts/connections/exchange-token` | Yes | Exchange Plaid public token. Idempotency-Key required. |
| POST | `/accounts/connections/{id}/refresh` | Yes | Refresh connection balances. Idempotency-Key required. |
| DELETE | `/accounts/connections/{id}` | Yes | Disconnect connection. Idempotency-Key required. |

### Transaction Endpoints (prefix: `/api/v1/transactions`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/transactions` | Yes | List transactions with pagination (?status, ?limit, ?offset) |
| GET | `/transactions/{id}` | Yes | Get transaction detail with authorization data |
| POST | `/transactions/authorize` | Yes | Legacy: simulate card auth. Idempotency-Key required. |
| POST | `/transactions/clear` | Yes | Legacy: settle pending transaction. Idempotency-Key required. |
| POST | `/transactions/reverse` | Yes | Legacy: reverse/refund. Idempotency-Key required. |
| POST | `/transactions/{id}/dispute` | Yes | File dispute on settled transaction. Idempotency-Key required. |

### Payment Endpoints (prefix: `/api/v1/payments`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/payments/route-preview` | Yes | Preview routing decision (no side effects) |
| GET | `/payments/routing-rules` | Yes | List user's routing rules |
| POST | `/payments/routing-rules` | Yes | Create routing rule. Idempotency-Key required. |
| PATCH | `/payments/routing-rules/{id}` | Yes | Update routing rule. Idempotency-Key required. |
| DELETE | `/payments/routing-rules/{id}` | Yes | Delete routing rule. Idempotency-Key required. |

### Rewards Endpoints (prefix: `/api/v1/rewards`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/rewards/balance` | Yes | Get points balance and tier |
| GET | `/rewards/history` | Yes | Get rewards history (?type, ?limit, ?offset) |
| POST | `/rewards/redeem` | Yes | Redeem points. Idempotency-Key required. |
| GET | `/rewards/offers` | Yes | List available offers |
| GET | `/rewards/offers/mine` | Yes | List user's activated offers |
| POST | `/rewards/offers/activate` | Yes | Activate an offer. Idempotency-Key required. |

### Wallet and Asset Endpoints (prefix: `/api/v1`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/wallets/link` | Yes | Link crypto wallet. Idempotency-Key required. |
| DELETE | `/wallets/{id}` | Yes | Disconnect wallet |
| GET | `/wallets` | Yes | List active wallets |
| GET | `/assets/positions` | Yes | Get asset positions with current prices |
| GET | `/assets/prices` | Yes | Get current prices for all supported assets |
| GET | `/assets/supported` | Yes | List supported collateral assets with LTV ratios |
| GET | `/spending-power` | Yes | Get available spending power |
| GET | `/spending-power/explain` | Yes | Full spending power breakdown |

### Credit and Repayment Endpoints (prefix: `/api/v1`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/credit-positions` | Yes | List credit positions (?status, ?limit, ?offset) |
| GET | `/credit-positions/{id}` | Yes | Get position detail with repayments and collateral |
| POST | `/repayments/create` | Yes | Create repayment. Idempotency-Key required. |
| GET | `/repayments` | Yes | List repayment history |
| POST | `/repayments/{id}/support` | Yes | Create support case for stuck repayment |

### Support Endpoints (prefix: `/api/v1/support`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/support/tickets` | Yes | List own tickets (?status, ?limit, ?offset) |
| POST | `/support/tickets` | Yes | Create ticket. Idempotency-Key required. |
| GET | `/support/tickets/{id}` | Yes | Get specific ticket |
| PATCH | `/support/tickets/{id}` | Yes | Update ticket. Idempotency-Key required. |
| GET | `/support/admin/tickets` | Admin | List all tickets |
| PATCH | `/support/admin/tickets/{id}` | Admin | Update any ticket. Idempotency-Key required. |

### Notification Endpoints (prefix: `/api/v1/notifications`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/notifications` | Yes | List notifications (?unread_only, ?limit, ?offset) |
| POST | `/notifications/{id}/read` | Yes | Mark notification as read |
| POST | `/notifications/read-all` | Yes | Mark all as read |
| POST | `/notifications/send` | Admin | Send custom notification. Idempotency-Key required. |

### Compliance Endpoints

**User endpoints (prefix: `/api/v1/compliance`):**

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/compliance/kyc/status` | Yes | Get own KYC status |
| POST | `/compliance/kyc/submit` | Yes | Submit KYC documents. Idempotency-Key required. |
| POST | `/compliance/aml/check` | Yes | Run AML screening check |

**Admin endpoints (prefix: `/api/v1/admin/compliance`):**

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/{user_id}/status` | Ops+ | Full compliance overview for user |
| POST | `/{user_id}/kyc/approve` | Ops+ | Approve KYC |
| POST | `/{user_id}/kyc/reject` | Ops+ | Reject KYC |
| POST | `/{user_id}/review` | Ops+ | Request manual review |
| POST | `/{user_id}/flag` | Ops+ | Add fraud flag |
| POST | `/{user_id}/restrict` | Ops+ | Restrict account (block/freeze) |
| POST | `/{user_id}/unrestrict` | Ops+ | Remove restriction |
| GET | `/cases` | Ops+ | List compliance cases (?status, ?case_type, ?limit) |
| POST | `/cases/{case_id}/resolve` | Ops+ | Resolve compliance case |
| POST | `/flags/{flag_id}/resolve` | Ops+ | Resolve fraud flag |

**Webhook endpoint:**

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/v1/webhooks/compliance` | Signature | Compliance provider webhook callback |

### Webhook Endpoints (prefix: `/api/v1/webhooks`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/webhooks/auth` | Signature | Card processor authorization webhook |
| POST | `/webhooks/clearing` | Signature | Card processor clearing/settlement webhook |
| POST | `/webhooks/reversal` | Signature | Card processor reversal/refund webhook |
| POST | `/webhooks/compliance` | Signature | Compliance provider webhook |

### Admin Endpoints (prefix: `/api/v1/admin`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/admin/me` | Support+ | Get admin user's profile and permissions |
| GET | `/admin/users` | Support+ | List users (?search, ?account_status, ?kyc_status, ?role) |
| GET | `/admin/users/{id}` | Support+ | Get user detail (profile, cards, accounts, txn count) |
| PATCH | `/admin/users/{id}/role` | Admin | Update user role |
| PATCH | `/admin/users/{id}/status` | Admin | Update account status (suspend/activate/close) |
| POST | `/admin/users/{id}/kyc-review` | Ops+ | Approve or reject KYC |
| GET | `/admin/transactions` | Support+ | List all transactions (?status, ?user_id) |
| GET | `/admin/stats` | Ops+ | System-wide statistics |
| GET | `/admin/audit-log` | Admin | View audit log (?actor_id, ?action, ?resource_type) |
| GET | `/admin/authorizations` | Ops+ | List payment authorizations (?user_id, ?status) |
| GET | `/admin/authorizations/{id}` | Ops+ | Full authorization inspection |
| GET | `/admin/credit-positions` | Ops+ | List all credit positions (?user_id, ?status) |
| GET | `/admin/credit-positions/{id}` | Ops+ | Full credit position inspection |
| GET | `/admin/wallets/{user_id}` | Support+ | Inspect user's wallets, positions, spending power |

### Website Endpoints (prefix: `/api/v1`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/waitlist` | No | Join waitlist. Rate-limited, disposable email blocked. |

---

## 6. Services Layer

All services live in `Backend/api/app/services/`. Each service is injectable via FastAPI `Depends()`.

### AuthService (`auth_service.py`)
- `signup(email, password, full_name, phone?, ip_address?)` — Create user via Supabase Auth, create profile, issue backend JWT
- `login(email, password, ip_address?)` — Authenticate via Supabase, issue backend JWT
- `logout(user_id, refresh_token?)` — Invalidate session
- `refresh(refresh_token)` — Issue new access token
- `get_me(user_id)` — Fetch user profile and role
- `verify_email(token)` — Confirm email verification

### CardService (`card_service.py`)
- `get_cards(user_id)` — List user's cards
- `get_card(card_id, user_id)` — Get single card with IDOR check
- `create_card(user_id, type, brand?, metadata?)` — Create virtual/physical card
- `freeze_card(card_id, user_id)` — Set status to frozen
- `unfreeze_card(card_id, user_id)` — Set status to active
- `update_card_status(card_id, user_id, status)` — Generic status update
- `get_controls(user_id)` — Get card controls
- `update_controls(user_id, body)` — Update spending limits, blocked categories

### PaymentService (`payment_service.py`) — Legacy v1
- `authorize(user_id, card_id, merchant, category, amount, currency, metadata?)` — Original auth flow
- `clear(transaction_id, final_amount?)` — Settle pending transaction
- `reverse(transaction_id, amount?, reason?)` — Reverse/refund

### PaymentV2Service (`payment_v2_service.py`) — Full decision engine
**10-step authorization pipeline:**
1. Validate card exists and is active
2. Check card is not frozen/cancelled
3. Compliance gate (profiles.compliance_status)
4. Risk scoring
5. Check card controls (single transaction limit)
6. Check daily spend limit
7. Check weekly spend limit
8. Calculate spending power
9. Check sufficient spending power
10. Create auth hold + journal entries

**Key methods:**
- `authorize(user_id, card_id, merchant, category, amount, currency, provider_event_id?)` — Full 10-step pipeline
- `clear_authorization(auth_id, final_amount, currency, provider_event_id?)` — Release hold, post settlement
- `reverse_authorization(auth_id, reversal_amount?, reason?, provider_event_id?)` — Void/refund
- `open_dispute(auth_id, user_id, reason)` — File dispute
- `expire_stale_holds()` — Sweep expired auth holds
- `get_app_transactions(user_id, status?, limit, offset)` — App-friendly transaction views
- `get_app_transaction_detail(transaction_id, user_id)` — Full detail with enrichment
- `admin_list_authorizations(user_id?, status?, limit)` — Admin view
- `admin_inspect_authorization(auth_id)` — Full audit trail

**15 decline codes:** Each maps to ISO 8583 provider codes and human-readable app messages.

### LedgerService (`ledger_service.py`) — Legacy v1
- Basic double-entry with Supabase REST fallback

### LedgerV2Service (`ledger_v2_service.py`) — Full double-entry engine
**10 financial flow patterns:**
1. Auth hold (debit user, credit platform auth hold)
2. Auth release (reverse the hold)
3. Clearing/settlement (debit hold, credit settlement)
4. Credit draw (debit receivable, credit settlement)
5. Repayment (debit cash, credit receivable)
6. Collateral reserve (debit collateral, credit user asset)
7. Collateral release (reverse reservation)
8. Fee posting (debit user, credit fee revenue)
9. Write-off (debit bad debt, credit receivable)
10. Adjustment (manual correction)

**Key methods:**
- `post_journal(journal_type, entries, reference_type?, reference_id?, idempotency_key?)` — Post balanced journal
- `reverse_journal(journal_id)` — Reverse all entries in a journal
- `get_account_balance(account_id)` — Current balance
- `record_webhook(provider, provider_event_id, event_type, payload)` — Dedup webhook events
- `mark_webhook_processed(webhook_id)` — Mark as processed
- `mark_webhook_failed(webhook_id, error)` — Mark as failed

**Accounting rules:**
- Assets/expenses: debit increases, credit decreases
- Liabilities/equity/revenue: credit increases, debit decreases
- Every journal must balance (sum of debits = sum of credits)

### WalletService (`wallet_service.py`)
- `link_wallet(user_id, address, wallet_type, label?)` — Link crypto wallet with address validation
- `disconnect_wallet(user_id, wallet_id)` — Set status to disconnected
- `get_wallets(user_id)` — List active wallets
- `get_asset_positions(user_id)` — Get positions for user
- `admin_get_user_wallets(user_id)` — Admin: all wallets
- `admin_get_user_positions(user_id)` — Admin: all positions

### PriceService (`price_service.py`)
- `fetch_prices(symbols?)` — Fetch from CoinGecko with 2-minute TTL cache
- Stale detection: prices older than 5 minutes flagged as stale
- Price exclusion: prices older than 15 minutes excluded from calculations
- In-memory cache with TTL

### SpendingPowerService (`spending_power_service.py`)
**Formula:** `spending_power = cash_balance + collateral_value * LTV - auth_holds - outstanding_debt - reserve`

- `calculate(user_id)` — Returns total spending power (clamped to >= 0)
- `explain(user_id)` — Full breakdown with per-asset details

Stale prices get 50% additional discount. Unsupported assets excluded entirely.

### AssetService (`asset_service.py`)
- Asset position management and syncing

### AssetRegistry (`asset_registry.py`)
5 supported collateral assets:

| Asset | Symbol | Haircut | LTV Ratio | Min Collateral |
|-------|--------|---------|-----------|----------------|
| Bitcoin | BTC | 20% | 80% | $50 |
| Ethereum | ETH | 25% | 75% | $25 |
| Solana | SOL | 35% | 65% | $25 |
| USD Coin | USDC | 2% | 98% | $10 |
| Tether | USDT | 5% | 95% | $10 |

### CreditService (`credit_service.py`)
- `get_user_positions(user_id, status?, limit, offset)` — List positions with pagination
- `get_position_detail(position_id, user_id)` — Full detail with repayments and collateral
- `create_repayment(user_id, credit_position_id, amount, source_type, source_account_id?, idempotency_key)` — Process repayment
- `get_user_repayments(user_id, limit, offset)` — Repayment history
- `create_support_case_for_stuck_repayment(user_id, repayment_id, description)` — Auto-creates high-priority support ticket
- `admin_list_positions(user_id?, status?, limit)` — Admin: list all positions
- `admin_get_position(position_id)` — Admin: full inspection

**Credit position state machine:** active -> partially_repaid -> repaid / defaulted / written_off / reversed

**Repayment rules:**
- Idempotent (idempotency_key on repayments table)
- Validates ownership + status + amount
- Posts REPAYMENT journal
- On full repayment: releases all collateral reservations atomically

### ComplianceService (`compliance_service.py`)
- `get_kyc_status(user_id)` — Current KYC status
- `submit_kyc(user_id, document_type, document_number, country, metadata?)` — Submit to provider
- `approve_kyc(user_id, reviewer_id?, notes?, reason_codes?)` — Admin approve
- `reject_kyc(user_id, reviewer_id?, notes?, reason_codes?)` — Admin reject
- `request_manual_review(user_id, reason, reviewer_id?)` — Flag for review
- `run_aml_check(user_id, transaction_id?, amount?, currency?)` — AML screening
- `add_fraud_flag(user_id, flag_type, severity, reason, source, details?, actor_id?)` — Add flag
- `restrict_account(user_id, restriction_type, reason, admin_id)` — Block/freeze
- `unrestrict_account(user_id, admin_id, notes?)` — Remove restriction (requires resolving all critical fraud flags first)
- `get_compliance_overview(user_id)` — Full compliance status for admin
- `list_cases(status?, case_type?, limit)` — List compliance cases
- `resolve_case(case_id, resolver_id, resolution, notes?)` — Resolve case
- `resolve_fraud_flag(flag_id, resolver_id, resolution_notes?)` — Resolve flag
- `handle_kyc_webhook(provider, provider_case_id, status, risk_level?, reason_codes?, details?)` — Process provider webhook
- `check_compliance_gate(user_id)` — Single function for payment engine: allowed/blocked

**Sync rules:**
- `kyc_records` is source of truth for KYC status
- `profiles.kyc_status` + `profiles.compliance_status` are synced
- Frozen status is admin-only (not overridden by automatic sync)
- Severity-based auto-blocking: critical -> blocked, high -> under_review

### RiskService (`risk_service.py`)
- Risk scoring for transactions
- Score thresholds: < 30 auto-approve, > 80 auto-decline, between = manual review

### RoutingService (`routing_service.py`)
- `route(user_id, amount, currency, merchant, category?)` — Determine which account to route a payment through

### RewardsService (`rewards_service.py`)
- `get_balance(user_id)` — Points balance and tier
- `get_history(user_id, reward_type?, limit, offset)` — History
- `redeem(user_id, points, destination, metadata?)` — Redeem points
- `get_available_offers()` — All offers
- `get_user_offers(user_id)` — User's activated offers
- `activate_offer(user_id, offer_id)` — Activate offer

### NotificationService (`notification_service.py`)
- `get_notifications(user_id, unread_only?, limit, offset)` — List notifications
- `mark_read(notification_id, user_id)` — Mark as read
- `mark_all_read(user_id)` — Mark all as read
- `send(user_id, notification_type, title, body)` — Send notification

### AuditService (`audit_service.py`)
- `log(actor_id, actor_type, action, resource_type, resource_id?, details?, ip_address?)` — Write audit entry
- `log_admin_action(admin_claims, action, resource_type, resource_id?, details?, ip_address?)` — Admin-specific audit

---

## 7. Admin Panel

**Technology:** Next.js 14 (App Router), Tailwind CSS, TypeScript
**Port:** 3001
**Location:** `Backend/apps/admin/`

### Pages

| Route | Page | Access |
|-------|------|--------|
| `/` | Dashboard (page.tsx) | Support+ |
| `/login` | Login page | Public |
| `/users` | User listing with filters | Support+ |
| `/users/[id]` | User detail (profile, cards, accounts, transaction count) | Support+ |
| `/transactions` | Transaction listing | Support+ |
| `/transactions/[id]` | Transaction detail | Support+ |
| `/cards` | Card management | Support+ |
| `/credit` | Credit positions listing | Ops+ |
| `/credit/[id]` | Credit position detail | Ops+ |
| `/repayments` | Repayment listing | Ops+ |
| `/wallets` | Wallet management | Support+ |
| `/webhooks` | Webhook events viewer | Ops+ |
| `/compliance` | Compliance cases | Ops+ |
| `/fraud` | Fraud flags | Ops+ |
| `/ledger` | Ledger entries | Ops+ |
| `/support` | Support cases | Support+ |
| `/support/[id]` | Support case detail | Support+ |
| `/audit` | Audit log | Admin |
| `/health` | System health | Ops+ |

### Components

- **DataTable** — sortable, paginated table with loading states
- **SearchFilter** — combined search + filter bar
- **StatCard** — dashboard metric card
- **StatusBadge** — color-coded status pills
- **Modal** — generic modal
- **ConfirmModal** — destructive action confirmation
- **Toast** — notification toasts
- **ActionButton** — 6-state button matching backend UI hints
- **RoleGuard** — role-based component visibility
- **Header** — top navigation bar
- **Sidebar** — left navigation

### Auth Flow

- **auth.ts** (client-side) — login, token storage, refresh
- **auth.server.ts** (server-side) — SSR-compatible auth for Next.js server components
- **middleware.ts** — Next.js middleware for route protection

### API Client (`lib/api.ts`)

Centralized fetch wrapper that:
- Auto-attaches Authorization header
- Handles token refresh on 401
- Parses standard envelope
- Supports query params

### Role-Based Access

| Role | Dashboard | Users | Transactions | Ledger | Compliance | Audit |
|------|-----------|-------|-------------|--------|------------|-------|
| support | View | View | View | - | - | - |
| ops | View | View | View | View | View | - |
| admin | View | View + Edit | View | View | View + Edit | View |

---

## 8. Mobile App

**Technology:** Expo / React Native, TypeScript
**Port:** 8081
**Location:** `gethrapp/`

### Tab Navigation (6 tabs)

| Tab | Screen | Icon |
|-----|--------|------|
| Home | `(tabs)/dashboard.tsx` | grid |
| Card | `(tabs)/card.tsx` | card |
| Wallet | `(tabs)/wallet.tsx` | wallet |
| Activity | `(tabs)/transactions.tsx` | list |
| Rewards | `(tabs)/rewards.tsx` | star |
| Settings | `(tabs)/settings.tsx` | settings |

### Screens

**Auth Group** `(auth)/`:
- `login.tsx` — Email/password login
- `verify.tsx` — Email verification

**Onboarding Group** `(onboarding)/`:
- `step-1.tsx` through `step-4.tsx` — 4-step onboarding flow

**Main Screens:**
- `accounts.tsx` — Account listing
- `account/[id].tsx` — Account detail
- `transaction/[id].tsx` — Transaction detail
- `notifications.tsx` — Notification center
- `limits.tsx` — Card spending limits
- `categories.tsx` — Blocked/allowed categories
- `security.tsx` — Security settings
- `replace-card.tsx` — Card replacement
- `order-card.tsx` — Order new card
- `offers/[id].tsx` — Offer detail

**Wallet Group** `wallet/`:
- `link.tsx` — Link new crypto wallet

**Repayment Group** `repayment/`:
- `index.tsx` — Repayment list
- `[id].tsx` — Repayment detail

**Support Group** `support/`:
- `index.tsx` — Support ticket list
- `ticket/[id].tsx` — Ticket detail
- `new.tsx` — Create ticket

**Automation Group** `automation/`:
- `rules/index.tsx` — Routing rules list
- `rules/new.tsx` — Create rule
- `rules/[id].tsx` — Edit rule

### Hooks (13 TanStack Query hooks)

| Hook | File | Purpose |
|------|------|---------|
| useProfile | `hooks/useProfile.ts` | Fetch/update user profile |
| useCard | `hooks/useCard.ts` | Cards CRUD, freeze/unfreeze |
| useAccounts | `hooks/useAccounts.ts` | Accounts + connections |
| useTransactions | `hooks/useTransactions.ts` | Transaction list + detail |
| useWallets | `hooks/useWallets.ts` | Wallet link/disconnect |
| useSpendingPower | `hooks/useSpendingPower.ts` | Spending power + explain |
| useCredit | `hooks/useCredit.ts` | Credit positions |
| useRepayments | `hooks/useRepayments.ts` | Repayment CRUD |
| useRewards | `hooks/useRewards.ts` | Points, offers, redemption |
| useRoutingRules | `hooks/useRoutingRules.ts` | Routing rule CRUD |
| useSupport | `hooks/useSupport.ts` | Support tickets |
| useNotifications | `hooks/useNotifications.ts` | Notifications list, mark read |
| useHealth | `hooks/useHealth.ts` | Backend health check |

All hooks use the centralized API client and produce standard loading/error/data states.

### Stores (4 Zustand stores)

| Store | File | State |
|-------|------|-------|
| authStore | `stores/authStore.ts` | user, profile, isAdmin, isLoading, isInitialized; login(), signup(), logout(), refreshToken(), initialize() |
| cardStore | `stores/cardStore.ts` | Card-specific local state |
| notificationStore | `stores/notificationStore.ts` | Notification badge count |
| networkStore | `stores/networkStore.ts` | Online/offline status |

### API Client (`lib/api.ts`)

Central `ApiClient` class with:
- **Base URL**: `EXPO_PUBLIC_API_URL` or `http://localhost:8001`
- **Timeout**: 30s default
- **Retry**: 3 attempts with exponential backoff (500ms base, 10s cap, jitter)
- **Auto-auth**: Reads access token from SecureStore, attaches as Bearer header
- **Token refresh**: On 401, transparently refreshes token and retries once
- **Idempotency**: Auto-generates UUID idempotency key for all mutations (POST, PATCH, PUT, DELETE)
- **Envelope parsing**: Unwraps `data` from standard envelope, throws `ApiError` on failure

`ApiError` class includes: code, message, retryable, details, statusCode.

### Secure Storage (`lib/secureStorage.ts`)

Uses Expo SecureStore (Keychain on iOS, EncryptedSharedPreferences on Android):
- `saveTokens(accessToken, refreshToken)`
- `getAccessToken()`, `getRefreshToken()`
- `clearTokens()`
- `hasTokens()`

### Network Monitor (`lib/network.ts`)

Uses `@react-native-community/netinfo` + periodic health pings to backend.

### UI Components

Located in `components/ui/`:
- **ActionButton** — 6-state button (idle, loading, success, disabled, retry, error) with `autoManage` prop
- **ScreenState** — Universal loading/error/empty/offline wrapper
- **Card** — Styled card container
- **Button** — Primary/secondary/outline button
- **Input** — Form input with validation
- **Badge** — Status badges
- **VirtualCard** — Card visualization
- **ListRow** — Standard list item
- **SectionHeader** — Section dividers
- **EmptyState** — Empty state with CTA
- **Skeleton** — Loading skeleton
- **Sheet** — Bottom sheet
- **Tabs** — Tab switcher
- **Toast** — Notification toast
- **Toggle** — Toggle switch

Top-level: `ErrorBoundary.tsx` — catches React render errors.

---

## 9. Website

**Technology:** React 18 + Vite, TypeScript, React Router DOM
**Port:** 5173
**Location:** `gethrmain/`

### Routes

| Path | Page | Loaded |
|------|------|--------|
| `/` | LandingPage | Eager |
| `/unlock` | UnlockPage | Eager |
| `/demo` | DemoPage | Eager |
| `/login` | LoginPage | Lazy |
| `/dashboard` | DashboardPage | Lazy |
| `/privacy` | PrivacyPage | Lazy |
| `/terms` | TermsPage | Lazy |
| `/download` | DownloadPage | Lazy |

### State Management

- **authStore** (`store/authStore.ts`) — Zustand store for website auth
- **demoStore** (`store/demoStore.ts`) — Demo/simulation state

### Payment Simulation Engine

Located in `lib/sim/`:
- `allocation.ts` — Portfolio allocation simulation
- `quote.ts` — Price quote simulation
- `runPayment.ts` — End-to-end payment flow simulation

### Features

- Motion (Framer Motion) animations
- Waitlist form submits to backend `POST /api/v1/waitlist`
- CSP meta tag in `index.html`
- Code-split lazy routes for performance

### Test Suites (4)

- `api-client.test.ts` — API client tests
- `waitlist-form.test.ts` — Form validation tests
- `pages.test.tsx` — Page render tests
- `routes.test.tsx` — Route configuration tests

---

## 10. Shared Packages

Root: `Backend/packages/` managed via npm workspaces.

### @gethr/types (`packages/types/`)

TypeScript type definitions shared between frontend apps:

| File | Types |
|------|-------|
| `common.ts` | ApiEnvelope, ErrorDetail, Meta, ButtonState, FrontendHint, PaginationParams |
| `user.ts` | User, Profile, SignupRequest, LoginRequest, TokenResponse, UserRole, AccountStatus, KYCStatus |
| `card.ts` | Card, CardControls, CardStatus, CardCreateRequest |
| `account.ts` | Account, FinancialConnection |
| `transaction.ts` | Transaction, TransactionStatus, TransactionType |
| `ledger.ts` | LedgerEntry, LedgerJournal |
| `api.ts` | API route type helpers |
| `website.ts` | WaitlistSubmitRequest, WaitlistSubmitResponse |
| `compliance.ts` | ComplianceStatus, KYCRecord, FraudFlag, ComplianceCase |
| `index.ts` | Re-exports all types |

### @gethr/config (`packages/config/`)

Platform-wide constants and API endpoint paths:

**constants.ts:**
- Rate limits: default 200/min, auth 10/min, transactions 30/min, cards 20/min, admin 100/min
- Timeouts: HTTP 30s, Plaid 15s, Stripe 20s, Circle 20s, DB 10s, Redis 5s, Webhook 10s
- Retry: 3 attempts, 1s base delay, 30s max delay, 0.1 jitter
- Pagination: 20 default, 100 max
- JWT: 30min access, 7day refresh
- Idempotency: 24h key expiration
- Card defaults: $5,000 single, $10,000 daily, $50,000 monthly
- Risk thresholds: < 30 approve, > 80 decline
- Supported currencies: USD, EUR, GBP, CAD, AUD, JPY, BTC, ETH, USDC, USDT
- Merchant category code mapping (44 MCCs -> 16 categories)
- High-risk categories: cash_advance, fuel

**endpoints.ts:**
All API paths as typed constants organized by domain (AUTH, USERS, CARDS, ACCOUNTS, CONNECTIONS, TRANSACTIONS, LEDGER, CRYPTO, REWARDS, COMPLIANCE, WEBHOOKS, WEBSITE, HEALTH, ADMIN).

### @gethr/logging (`packages/logging/`)

- `logger.ts` — Structured JSON logger
- `sanitizer.ts` — PII sanitizer (removes emails, phone numbers, tokens from log output)
- `index.ts` — Re-exports

---

## 11. Infrastructure

### Docker

**docker-compose.yml** (development):
- `api` — FastAPI app, built from `infra/docker/api.Dockerfile`, port 8000
- `postgres` — PostgreSQL 16 Alpine, port 5432, auto-applies migrations from `/docker-entrypoint-initdb.d`
- `redis` — Redis 7 Alpine, port 6379, 128MB maxmemory with LRU eviction

**docker-compose.test.yml** — Test-specific overrides

### Cloud Run (Production)

**service.yaml** — Knative Service definition:
- Region: us-central1
- Min scale: 1, Max scale: 10
- Container concurrency: 80
- CPU: 2 vCPU, Memory: 1Gi
- CPU throttling: disabled
- Startup CPU boost: enabled
- Execution environment: gen2
- Startup probe: `/health` every 5s, 10 failures
- Liveness probe: `/health` every 15s, 3 failures

**13 GCP Secret Manager secrets:**
- supabase-url, supabase-service-key
- database-url, redis-url
- jwt-secret-key, field-encryption-key
- plaid-client-id, plaid-secret
- stripe-secret-key, circle-api-key
- sendgrid-api-key, sentry-dsn
- webhook-signing-secret

### CI/CD (GitHub Actions)

**6 workflows:**

| Workflow | Triggers | Jobs |
|----------|----------|------|
| api-ci.yml | Push/PR to main (api/** paths) | lint (ruff + mypy), test (with Postgres + Redis services, applies all 7 migrations), build Docker image |
| admin-ci.yml | Push/PR to main (apps/admin/**) | lint, test, build |
| website-ci.yml | Push/PR to main (gethrmain/**) | lint, test, build |
| deploy-api.yml | Push to main (api/**) | Build + push to GCR, deploy to Cloud Run |
| deploy-admin.yml | Push to main (apps/admin/**) | Build + deploy to Vercel |
| deploy-website.yml | Push to main (gethrmain/**) | Build + deploy to Vercel |

### Vercel Configuration

Security headers via `infra/vercel/`:
- CSP (Content-Security-Policy)
- HSTS (Strict-Transport-Security)
- X-Frame-Options: DENY
- X-Content-Type-Options: nosniff
- Referrer-Policy: strict-origin-when-cross-origin

### Rollback

`infra/scripts/rollback.sh` — Cloud Run revision rollback script.

---

## 12. Security Architecture

### Authentication

1. **JWT-based**: HS256 algorithm, backend-issued tokens
2. **Access token**: 30-minute expiry
3. **Refresh token**: 7-day expiry
4. **Token storage**: SecureStore on mobile (Keychain/EncryptedSharedPreferences), httpOnly cookies on web
5. **Token refresh**: Automatic on 401, coalesced for concurrent requests
6. **Production requirement**: JWT secret must be >= 32 characters

### CORS

- Configurable origins via `CORS_ORIGINS` env var
- Credentials allowed
- All methods and headers allowed
- Exposes X-Request-Id and X-RateLimit-Remaining

### Webhook Security

- **Signature verification**: HMAC-SHA256 per provider (Stripe, Marqeta, Lithic, generic)
- **Replay protection**: 5-minute timestamp window, rejects future timestamps (> 1 minute skew)
- **Idempotency**: `webhook_events` table with UNIQUE(provider, provider_event_id)
- **Production enforcement**: Rejects unsigned webhooks when `WEBHOOK_SIGNING_SECRET` is set

### IDOR Protection

- All user-facing endpoints use `get_current_user_id()` from JWT — never trust client-submitted user_id
- Compliance AML check: "SECURITY: Always use the authenticated user's ID, never body.user_id"
- Card operations: card lookup verifies card.user_id matches authenticated user
- Credit operations: validate ownership before repayment

### Rate Limiting

- slowapi with fixed-window strategy
- Key: user ID (authenticated) or IP (anonymous)
- Default: 200/minute
- Backed by Redis (or in-memory fallback)

### Field Encryption

- `FIELD_ENCRYPTION_KEY` for encrypting sensitive fields at rest
- Provider tokens stored encrypted in `provider_connections.access_token_encrypted`
- IP addresses hashed (SHA-256) before storage in waitlist

### Row-Level Security

- All tables have RLS enabled
- Financial truth tables (ledger, webhooks, compliance): deny all via RLS — only accessible via service role
- User-facing tables: users can read own rows

### Sentry

- PII disabled (`send_default_pii=False`)
- 10% trace and profile sampling
- Stacktraces attached for debugging

---

## 13. Payment Flow

### Card Tap to Settlement (complete flow)

```
1. CARD TAP
   User taps card at merchant terminal

2. WEBHOOK: /api/v1/webhooks/auth
   Card processor sends authorization webhook
   |
   +-- Verify webhook signature (HMAC-SHA256)
   +-- Check replay protection (5-minute window)
   +-- Deduplicate via webhook_events table
   +-- Look up card -> user_id

3. AUTHORIZATION (10-step pipeline)
   PaymentV2Service.authorize()
   |
   +-- Step 1: Validate card exists
   +-- Step 2: Card not frozen/cancelled
   +-- Step 3: Compliance gate (profiles.compliance_status)
   +-- Step 4: Risk scoring (0-100)
   +-- Step 5: Single transaction limit check
   +-- Step 6: Cumulative daily spend check
   +-- Step 7: Cumulative weekly spend check
   +-- Step 8: Calculate spending power
   |   +-- Cash balance
   |   +-- Crypto collateral * LTV ratio
   |   +-- Minus: existing holds + debt + reserve
   |   +-- Stale prices get 50% additional discount
   +-- Step 9: Sufficient spending power?
   +-- Step 10: Create auth hold
       +-- Insert payment_authorization (status: approved)
       +-- Post auth_hold journal (debit user, credit platform:auth_hold)
       +-- Set expires_at = now + 7 days

   -> Return approve/decline to processor

4. CLEARING (settlement)
   WEBHOOK: /api/v1/webhooks/clearing
   |
   +-- Verify signature + replay protection
   +-- Deduplicate
   +-- PaymentV2Service.clear_authorization()
       +-- Release auth hold journal (reverse)
       +-- Post clearing journal (debit user, credit provider settlement)
       +-- Create payment_clearing_event
       +-- Create settled transaction
       +-- If amount > auth hold: create credit position (debt)
       +-- Update payment_authorization.status = 'cleared'

5. (If credit was created) REPAYMENT
   User repays via app -> POST /api/v1/repayments/create
   |
   +-- Validate ownership, status, amount
   +-- Post REPAYMENT journal (debit cash, credit receivable)
   +-- Update credit_position.outstanding_amount
   +-- If fully repaid: release all collateral reservations
```

### Force-Post (Clearing Without Auth)

For offline/recurring transactions where no prior authorization exists:
- Creates both auth and clearing in one step
- Logged as `clearing_without_auth`

### Dispute Flow

```
POST /api/v1/transactions/{id}/dispute
|
+-- Validate transaction is in 'cleared' status
+-- Set disputed_at timestamp
+-- Record dispute_reason
+-- Create support case (category: transaction_dispute)
```

---

## 14. Compliance System

### Provider Abstraction Layer

Three abstract base classes define provider-agnostic interfaces:

**KYCProvider ABC:**
- `submit_verification(user_id, document_type, country, metadata?)` -> KYCResult
- `get_verification_status(provider_case_id)` -> KYCResult
- `parse_webhook(payload)` -> KYCResult
- `verify_webhook_signature(payload, signature, secret)` -> bool

**AMLProvider ABC:**
- `screen_transaction(user_id, amount, currency, transaction_id?, metadata?)` -> AMLResult
- `screen_user(user_id, full_name, date_of_birth?, country?)` -> AMLResult

**SanctionsProvider ABC:**
- `screen(full_name, date_of_birth?, country?, metadata?)` -> SanctionsResult

**Normalized result types:**
- `KYCResult`: provider, provider_case_id, decision (approved/rejected/needs_review/pending/error), risk_level, reason_codes
- `AMLResult`: provider, risk_score (0-100), flagged, reasons
- `SanctionsResult`: provider, hit, matches, risk_level

Currently uses `StubProvider` for development.

### KYC Lifecycle

```
not_started -> pending -> approved
                       -> rejected
                       -> needs_review -> manual_review -> approved
                                                        -> rejected
                       -> expired
```

### Compliance Gate

Single function `check_compliance_gate(user_id)` called by payment engine:
- `clear` -> allowed
- `under_review` -> allowed (with monitoring)
- `blocked` -> denied
- `frozen` -> denied (admin-only state, not overridden by automatic sync)

### Fraud Flag Severity Rules

| Severity | Auto-Action |
|----------|-------------|
| critical | profiles.compliance_status = 'blocked' |
| high | profiles.compliance_status = 'under_review' |
| medium | Creates compliance case, no auto-block |
| low | Logged only |

### Unrestrict Requirements

Before unrestricting an account, all critical fraud flags must be resolved first.

---

## 15. Credit and Collateral System

### Credit Position Lifecycle

```
Card tap creates credit when spending exceeds cash balance:

1. Authorization approved (amount > cash balance)
2. Clearing settles, creates credit_position:
   - original_amount: portion backed by collateral
   - outstanding_amount: starts equal to original
   - collateral_value: locked assets
   - ltv_at_open: LTV ratio at creation

3. Collateral reserved:
   - collateral_reservations created (one per asset)
   - collateral_events logged (type: reserved)

4. User repays:
   - Partial: outstanding_amount decreases, status = partially_repaid
   - Full: outstanding_amount = 0, status = repaid
   - On full repayment: all collateral_reservations released atomically

5. Edge cases:
   - Default: due_at passed, status = defaulted
   - Write-off: bad debt journal posted, status = written_off
   - Reversed: original auth voided, status = reversed
```

### Collateral Events

| Event | Description |
|-------|-------------|
| reserved | Assets locked against credit position |
| margin_call | LTV ratio exceeded threshold |
| partial_liquidation | Partial collateral sold to maintain LTV |
| liquidation | Full collateral sold |
| released | Assets unlocked after repayment |
| revalued | Collateral value updated on price change |

### Repayment Button State (UI Hint)

```json
{
  "ui": {
    "repay_button_state": "idle"    // if status in (active, partially_repaid) AND outstanding > 0
                                     // "disabled" otherwise
  }
}
```

---

## 16. Test Architecture

### Backend Tests (24 files)

Located in `Backend/api/tests/`:

| File | Focus |
|------|-------|
| conftest.py | Shared fixtures, mock repositories |
| test_health.py | Health endpoints |
| test_auth.py | Auth flow (signup, login, refresh, logout) |
| test_cards.py | Card CRUD, freeze/unfreeze/cancel, controls |
| test_payments.py | Legacy payment flow |
| test_payment_v2.py | Full authorization pipeline, clearing, reversal |
| test_routing.py | Payment routing rules |
| test_connections.py | Plaid link, exchange, refresh, disconnect |
| test_ledger.py | Legacy ledger entries |
| test_ledger_v2.py | Double-entry posting, journal reversal |
| test_wallets.py | Wallet link/disconnect, positions, prices, spending power |
| test_credit.py | Credit positions, repayments, collateral |
| test_roles.py | Role-based access control |
| test_logging.py | Structured logging |
| test_validation.py | Request validation |
| test_website.py | Waitlist endpoint |
| test_compliance_v2.py | KYC lifecycle, AML, fraud flags, compliance cases |
| test_infra.py | Health, secrets, config, Sentry, deployment smoke |
| test_services_unit.py | Unit tests for individual services |
| test_security_auth.py | Auth security (token validation, IDOR) |
| test_financial_integrity.py | Ledger balance verification, double-entry invariants |
| test_webhooks_providers.py | Webhook signature verification, replay protection |
| test_e2e_scenarios.py | End-to-end scenarios (card tap to settlement) |
| test_api_integration.py | API integration tests |

**Total tests:** 316 passing (as of Prompt 11)

### Admin Panel Tests

Located in `Backend/apps/admin/src/__tests__/`:
- `middleware.test.ts` — Middleware tests
- `role-guard.test.tsx` — RoleGuard component tests
- `data-table.test.tsx` — DataTable component tests
- `api-client.test.ts` — API client tests

**Total admin tests:** 146 passing

### Mobile App Tests

6 test suites, 83 tests passing covering:
- API client (retry, refresh, envelope parsing)
- SecureStore token management
- Network monitoring
- Hook data flow
- ScreenState component
- ActionButton states

### Website Tests

4 test suites, 30 tests passing:
- API client tests
- Waitlist form validation
- Page render tests
- Route configuration tests

### Running Tests

```bash
# Backend
cd Backend/api && python -m pytest tests/ -v

# Admin panel
cd Backend/apps/admin && npm test

# Website
cd gethrmain && npm test

# Mobile (requires Expo test runner)
cd gethrapp && npx jest
```

---

## 17. Environment and Configuration

### Environment Variables (Settings class in `config.py`)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| SUPABASE_URL | Yes | - | Supabase project URL |
| SUPABASE_ANON_KEY | No | "" | Supabase anon key (client auth flows) |
| SUPABASE_SERVICE_KEY | No | "" | Supabase service role key (also accepts SUPABASE_SERVICE_ROLE_KEY) |
| SUPABASE_JWT_SECRET | No | "" | Supabase JWT secret |
| DATABASE_URL | No | "" | Direct Postgres connection (optional, falls back to Supabase REST) |
| JWT_SECRET_KEY | Yes | - | Backend JWT signing key (>= 32 chars in production) |
| JWT_ALGORITHM | No | "HS256" | JWT algorithm |
| JWT_ACCESS_TOKEN_EXPIRE_MINUTES | No | 30 | Access token lifetime |
| JWT_REFRESH_TOKEN_EXPIRE_DAYS | No | 7 | Refresh token lifetime |
| REDIS_URL | No | "redis://localhost:6379/0" | Redis URL (rate limiting, caching) |
| FIELD_ENCRYPTION_KEY | No | "" | AES key for field-level encryption |
| PLAID_CLIENT_ID | No | "sandbox" | Plaid client ID |
| PLAID_SECRET | No | "sandbox" | Plaid secret |
| PLAID_ENV | No | "sandbox" | Plaid environment |
| STRIPE_SECRET_KEY | No | "" | Stripe API key |
| STRIPE_ISSUING_ENABLED | No | false | Enable Stripe Issuing |
| CIRCLE_API_KEY | No | "" | Circle API key |
| CIRCLE_ENV | No | "sandbox" | Circle environment |
| COINGECKO_API_KEY | No | "" | CoinGecko API key |
| SENDGRID_API_KEY | No | "" | SendGrid API key |
| SENDGRID_FROM_EMAIL | No | "noreply@gethr.app" | Sender email |
| SENTRY_DSN | No | "" | Sentry error tracking DSN |
| SENTRY_TRACES_SAMPLE_RATE | No | 0.1 | Sentry trace sampling (10%) |
| SENTRY_PROFILES_SAMPLE_RATE | No | 0.1 | Sentry profile sampling (10%) |
| WEBHOOK_SIGNING_SECRET | No | "" | Shared secret for webhook HMAC |
| APP_ENV | No | "development" | Environment name |
| APP_DEBUG | No | false | Enable debug mode (shows /docs, /redoc) |
| LOG_LEVEL | No | "INFO" | Logging level |
| CORS_ORIGINS | No | ["http://localhost:3000"] | Allowed CORS origins (JSON array or comma-separated) |

### Mobile App Environment

| Variable | Default | Description |
|----------|---------|-------------|
| EXPO_PUBLIC_API_URL | http://localhost:8001 | Backend API base URL |

### Ports

| Service | Port | Environment |
|---------|------|-------------|
| FastAPI Backend | 8001 | Development |
| FastAPI Backend | 8000 | Docker / Cloud Run |
| Next.js Admin | 3001 | Development |
| React/Vite Website | 5173 | Development |
| Expo Mobile | 8081 | Development |
| PostgreSQL | 5432 | Docker |
| Redis | 6379 | Docker |

### Production Domains (from Cloud Run CORS config)

- `https://app.gethr.com` — Mobile app API
- `https://admin.gethr.com` — Admin panel

---

## 18. Design Patterns

### Standard API Envelope

Every response follows this shape:

```json
{
  "ok": true,
  "data": { ... },
  "error": null,
  "meta": {
    "request_id": "uuid",
    "page": 1,
    "per_page": 20,
    "total": 100
  },
  "ui": {
    "button_state": "success",
    "message": "Card created",
    "retry_after_ms": null,
    "disabled_reason": null
  }
}
```

### 6-State Button Model

Backend signals frontend button state via `ui.button_state`:
- **idle** — ready for user interaction
- **loading** — processing (frontend manages this)
- **success** — operation completed (with message)
- **disabled** — action not available (with disabled_reason)
- **retry** — temporary failure, safe to retry (with retry_after_ms)
- **error** — permanent failure

### Integration Abstraction Pattern

All external providers implement abstract base classes:
- `BankConnectionProvider` (Plaid)
- `CardIssuingProvider` (Stripe)
- `StablecoinProvider` (Circle)
- `KYCProvider`, `AMLProvider`, `SanctionsProvider` (Compliance)

This allows swapping providers without changing business logic.

### Double-Entry Ledger

Every financial event produces a journal with balanced entries:
```
Journal: "auth_hold"
  Entry 1: DEBIT  user:cash:USER_ID     $100  (reduces user balance)
  Entry 2: CREDIT platform:auth_hold     $100  (increases hold liability)
  SUM(debits) = SUM(credits) ✓
```

### Idempotency

- All mutation endpoints require `Idempotency-Key` header
- Keys stored in `idempotency_keys` table with 24-hour expiry
- Duplicate requests return cached response
- Mobile app auto-generates UUID keys for every mutation

### Repository Pattern

`SupabaseRepository` wraps Supabase REST client with typed methods:
- `select(table, filters?, order?, limit?, offset?)` -> list
- `select_one(table, filters?)` -> dict | None
- `insert(table, data)` -> dict
- `update(table, data, filters)` -> dict
- `delete(table, filters)` -> void
- `count(table, filters?)` -> int

### Connection Verification

All endpoints pre-check their dependencies via `_verify_repo()`:
- On failure: returns 503 with `dependency` field in error details
- Prevents cascading failures from broken DB connections

### IDOR Prevention

User-facing endpoints always derive `user_id` from JWT claims, never from request body or URL params. Admin endpoints verify caller has appropriate role before accessing other users' data.

---

## 19. Build Prompt History

The platform was built through 12 iterative prompts (Prompts 1-11 complete, Prompt 12 not started):

| Prompt | Focus | Status | Key Deliverables |
|--------|-------|--------|------------------|
| 1 | Architecture Foundation | COMPLETE | 146 files, monorepo structure, docs |
| 2 | Backend Core, Auth, API Contracts | COMPLETE | 99 tests, Supabase Auth, JWT, dual clients |
| 3 | DB Schema, Ledger Core, Financial Truth | COMPLETE | 131 tests (32 new), 18 tables, LedgerV2Service |
| 4 | Wallet Linking, Assets, Prices, Spending Power | COMPLETE | 169 tests (38 new), 5 assets, PriceService, SpendingPowerService |
| 5 | Card Model, Payment Auth Decision Engine | COMPLETE | 203 tests (34 new), 10-step pipeline, 15 decline codes, webhooks |
| 6 | Credit Lifecycle, Repayments, Collateral | COMPLETE | 243 tests (40 new), CreditService, collateral reserve/release |
| 7 | Admin Panel | COMPLETE | 146 admin tests, Next.js 14, role-based access, 8+ pages |
| 8 | Mobile App Integration | COMPLETE | 83 mobile tests, centralized API client, 13 hooks, SecureStore |
| 9 | Website Cleanup, Waitlist, Legal, Download | COMPLETE | 259 backend tests (16 new), 30 website tests, waitlist API |
| 10 | Compliance, KYC/AML/Fraud Abstraction | COMPLETE | 292 tests (33 new), provider ABCs, ComplianceService v2 |
| 11 | Hosting, Infra, Secrets, Monitoring, Rollbacks | COMPLETE | 316 tests (24 new), Sentry, CI/CD, Cloud Run, security headers |
| 12 | (Not started) | - | - |

**Cumulative test counts:**
- Backend API: 316 tests
- Admin panel: 146 tests
- Mobile app: 83 tests
- Website: 30 tests
- **Total: 575+ tests**

---

## 20. Security & Performance Hardening (Session — 2026-03-10)

### Security Fixes Applied

#### CRITICAL — IDOR in /clear and /reverse Endpoints
- **File:** `Backend/api/app/services/payment_service.py`
- **Issue:** `clear()` and `reverse()` methods accepted `transaction_id` without validating ownership. Any authenticated user could clear/reverse any other user's transactions.
- **Fix:** Added `user_id` parameter to both methods. Queries now filter by `{"id": transaction_id, "user_id": user_id}`.
- **Router:** `Backend/api/app/routers/transactions.py` — updated to pass `user_id` from JWT claims to both service calls.

#### HIGH — CORS Too Permissive
- **File:** `Backend/api/app/middleware/cors.py`
- **Issue:** `allow_methods=["*"]` and `allow_headers=["*"]` — allows TRACE, CONNECT, and arbitrary header injection.
- **Fix:** Restricted to explicit list: `["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]` and named headers: `Authorization`, `Content-Type`, `Accept`, `Idempotency-Key`, `X-Request-Id`, `X-Correlation-Id`.

#### HIGH — Security Headers Incomplete
- **File:** `Backend/api/app/middleware/security_headers.py`
- **Fix:** Added `Cache-Control: no-store` to all API responses (prevents caching of authenticated data). Fixed HSTS to check `X-Forwarded-Proto` header for proxied HTTPS.

#### HIGH — SecureStorage Silent Failures in Production
- **File:** `gethrapp/lib/secureStorage.ts`
- **Issue:** Token storage errors were swallowed silently in production (`__DEV__` gated). If `saveTokens()` failed, user would silently lose auth.
- **Fix:** `saveTokens()` now throws on failure (callers must handle). All other methods log errors unconditionally.

#### MEDIUM — Supabase count() Fetching All Rows
- **File:** `Backend/api/app/integrations/supabase_client.py`
- **Issue:** `count()` used `select("*", count="exact")` which fetched all row data just to get a count.
- **Fix:** Added `head=True` parameter — sends HEAD request, returns only the count without row data.

### Performance Fixes Applied

#### Batch Dashboard Endpoint (NEW)
- **File:** `Backend/api/app/routers/dashboard.py`
- **Endpoint:** `GET /api/v1/dashboard?tx_limit=5`
- **Purpose:** Returns all dashboard data in one request instead of 6+ parallel requests.
- **Implementation:** Uses `asyncio.gather()` to run all sub-queries concurrently server-side. Each sub-query has its own try/except so partial failures don't break the whole response.
- **Returns:** `{ accounts, spending_power, card, rewards, recent_transactions, offers }`
- **Registered in:** `Backend/api/main.py`

#### Mobile: Batch Dashboard Hook
- **File:** `gethrapp/hooks/useDashboard.ts`
- **Hook:** `useDashboard(txLimit)` — single React Query hook that hits the batch endpoint.
- **Cache:** `staleTime: 2min`, `gcTime: 10min` (dashboard viewed frequently).

#### Mobile: Dashboard Screen Simplified
- **File:** `gethrapp/app/(tabs)/dashboard.tsx`
- **Before:** 7 hooks (useTotalBalance, useSpendingPower, useRewardsSummary, useCard, useRecentTransactions, useOffers, useUpdateCardControls) + InteractionManager deferral.
- **After:** 1 hook (useDashboard) + useUpdateCardControls for freeze action. Derived values computed from batch response.
- **Impact:** Single network round-trip. ~6x fewer HTTP requests on dashboard load.

#### Mobile: Reactive Auth Guards (CRITICAL)
- **File:** `gethrapp/hooks/useAuth.ts` (NEW)
- **Issue:** All ~50 hooks used `useAuthStore.getState().user` in `enabled` field — this is a stale snapshot that never re-evaluates when user logs in/out. Queries would fail to start after login or continue running after logout.
- **Fix:** Created `useIsAuthenticated()` hook that reactively subscribes to the Zustand store. Updated all 18 hook files to use it.
- **Files changed:** useCard.ts, useAccounts.ts, useTransactions.ts, useSpendingPower.ts, useRewards.ts, useProfile.ts, useNotifications.ts, useWallets.ts, useRepayments.ts, useSupport.ts, useCredit.ts, useAnalytics.ts, useRecurring.ts, usePortfolio.ts, useCardCustomization.ts, useReports.ts, useSmartNotifications.ts, useTransfer.ts, useRoutingRules.ts.

#### Mobile: Query Client Retry Jitter
- **File:** `gethrapp/lib/queryClient.ts`
- **Issue:** Exponential backoff had no jitter — thundering herd on reconnect.
- **Fix:** Added 30% random jitter to retry delay.

### Known Issues Identified (Not Yet Fixed)

| Severity | Issue | Location |
|----------|-------|----------|
| HIGH | Rate limiting missing on all mutation endpoints (cards, rewards, payments, credit, wallets, support) | Backend routers |
| HIGH | Plaid access tokens stored in plaintext JSON metadata | accounts.py:91 |
| MEDIUM | Query parameters (status, category) unvalidated enums | transactions.py, support.py, credit.py |
| MEDIUM | Currency fields lack max_length/pattern validation | payment.py, transaction.py |
| MEDIUM | No error boundary in React Native root layout | app/_layout.tsx |
| MEDIUM | 30s unconditional health polling drains battery | lib/network.ts |
| MEDIUM | Infinite query pagination can cause memory leak on heavy scroll | useTransactions.ts |
| LOW | X-Forwarded-For trusted without proxy validation | dependencies.py:208 |
| LOW | Admin email hardcoded in authStore | stores/authStore.ts:10 |

---

## 21. NFC Tap-to-Pay MVP Build (Session — 2026-03-10)

Full end-to-end NFC tap-to-pay MVP implementation. 8 parallel agents built the complete system.

### Architecture Overview

```
                 ┌──────────────────────────┐
                 │     NFC CARD TAP         │
                 │  (ACR122U USB reader)    │
                 └─────────────┬────────────┘
                               │
                               ▼
                 ┌──────────────────────────┐
                 │     POS / NFC READER     │
                 │  Python terminal app     │
                 │  reads UID, sends req    │
                 └─────────────┬────────────┘
                               │
                               ▼
                 ┌──────────────────────────┐
                 │      API GATEWAY         │
                 │  POS API key auth        │
                 │  rate limiting           │
                 │  idempotency check       │
                 │  request validation      │
                 └─────────────┬────────────┘
                               │
             ┌─────────────────┼──────────────────┐
             │                 │                  │
             ▼                 ▼                  ▼
  ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
  │ CORE BACKEND     │ │ AI OPTIMIZATION  │ │ COMPLIANCE/RISK  │
  │ PaymentEngine    │ │ rule-based MVP   │ │ KYC gate         │
  │ 10-step pipeline │ │ route recommend  │ │ AML scoring      │
  │ approve/decline  │ │ risk scoring     │ │ fraud flags      │
  │ (DECIDES)        │ │ (ADVISES)        │ │ (GATES)          │
  └────────┬─────────┘ └────────┬─────────┘ └────────┬─────────┘
           │                    │                    │
           └────────────┬───────┴────────────┬───────┘
                        ▼                    ▼
              ┌──────────────────┐  ┌ ─ ─ ─ ─ ─ ─ ─ ─ ┐
              │ PAYMENT ENGINE   │    BLOCKCHAIN BACKEND
              │ auth holds       │  │ collateral lock   │
              │ clearing         │    wallet balances
              │ settlement       │  │ escrow state      │
              │ ledger writes    │    (SEPARATE TEAM —
              └────────┬─────────┘  │  placeholder)     │
                       │            └ ─ ─ ─ ┬ ─ ─ ─ ─ ┘
                       └──────────┬──────────┘
                                  ▼
                      ┌────────────────────────┐
                      │ DATABASE + LEDGER      │
                      │ Supabase Postgres      │
                      │ double-entry journals  │
                      │ positions + holds      │
                      └───────────┬────────────┘
                                  │
          ┌───────────────────────┼────────────────────────┐
          │                       │                        │
          ▼                       ▼                        ▼
┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐
│ MOBILE APP       │   │ WEBSITE          │   │ ADMIN PANEL      │
│ Expo / RN        │   │ Vite + React     │   │ Next.js 14       │
│ user sees state  │   │ user sees state  │   │ ops sees truth   │
└──────────────────┘   └──────────────────┘   └──────────────────┘
```

**Notes:**
- **Blockchain Backend** (dashed box) is a separate team's deliverable — currently a placeholder interface. The CollateralService stubs the calls; when the blockchain team delivers, swap the stub for real on-chain calls.
- **Core Backend DECIDES**, AI ADVISES (recommendations only), Compliance GATES (blocks if KYC/AML fails).
- NFC only (ACR122U reader) — no Apple Pay or phone tap for MVP.

### New Files Created

#### Database Migration
- **`Backend/api/app/migrations/009_mvp_tap_payment_tables.py`** — Python migration (395 lines)
- **`Backend/infra/supabase/migrations/009_mvp_tap_payment_tables.sql`** — Raw SQL migration (264 lines)

Tables created/altered:
| Table | Purpose |
|-------|---------|
| `payment_authorizations` (ALTER) | Added 5 columns: `mcc`, `route`, `ai_recommendation`, `device_id`, `tap_id` |
| `collateral_reservations` | Tracks crypto collateral locked against payment authorizations |
| `collateral_events` | Immutable audit log for collateral lifecycle events |
| `asset_price_snapshots` | Cached price feeds with composite index for fast lookups |
| `pos_terminals` | Registered POS devices with hashed API keys |
| `nfc_card_mappings` | Maps physical NFC UIDs to gethr cards |

All DDL is idempotent. RLS enabled on every table. FK references use `auth.users(id)`.

#### Payment Decision Engine
- **`Backend/api/app/services/payment_engine.py`** (414 lines) — Core approve/decline authority
- **`Backend/api/app/schemas/pos.py`** (112 lines) — Request/response models with validators

10-step authorization pipeline:
1. Amount validation (positive, max 2 decimals, max $50K)
2. Card validation (active, not expired)
3. Account status (active, not suspended)
4. Compliance gate (KYC cleared)
5. MCC check (blocked: gambling 7995, crypto exchange 6051, securities 6211)
6. Card controls (limits, blocked categories)
7. Risk scoring (via existing RiskService)
8. Spending power calculation (cash + crypto flash LTV)
9. Route selection: cash (preferred) → hybrid → crypto_backed → decline
10. Final decision with AI recommendation attached

Constants: LTV 0.65, reserve buffer 5%, auth hold expiry 7 days, max $50K.

#### POS Router
- **`Backend/api/app/routers/pos.py`** (486 lines) — 3 endpoints

| Endpoint | Purpose |
|----------|---------|
| `POST /api/v1/pos/tap-authorize` | Full NFC tap authorization: POS auth via X-POS-API-Key, NFC UID resolution, decision engine, ledger write, collateral reserve |
| `POST /api/v1/pos/clear` | Settlement: release auth hold, create transaction, write clearing ledger journal |
| `POST /api/v1/pos/reverse` | Void/refund: release collateral, reverse credit position, write reversal journal |

POS terminal authenticates via `X-POS-API-Key` header (SHA-256 hash compared against `pos_terminals` table). POS endpoints bypass JWT middleware.

#### AI Optimization Service
- **`Backend/api/app/services/ai_optimizer.py`** — Rule-based scoring engine
- **`Backend/api/app/models/ai.py`** — Pydantic models (TransactionContext, AIRecommendation, enums)

AI RECOMMENDS only — does NOT decide final money movement, write ledger, or mutate DB.

| Feature | Implementation |
|---------|---------------|
| Risk scoring | 8 factors: amount anomaly, velocity, high-risk MCC, unknown terminal, unusual hour, large round amounts, new MCC. Score 0-100 → low/medium/high/critical |
| Route recommendation | cash/crypto_backed/hybrid based on balances, adjusts confidence for risk and volatility |
| Reserve buffer | Base 5%, +5% for >10% volatility, +10% for >20%, +3% for >80% LTV, +2% for multiple positions. Capped at 50% |
| Anomaly detection | 8 conditions: high amount, rapid velocity, first MCC, unusual hour, rapid succession |
| Explanation | Human-readable text explaining routing decision |

#### Collateral Service
- **`Backend/api/app/services/collateral_service.py`** — Full reservation lifecycle
- **`Backend/api/app/schemas/collateral.py`** — Models for reservations, margin status
- **`Backend/api/app/routers/collateral.py`** — 5 endpoints under `/api/v1/collateral`

| Endpoint | Purpose |
|----------|---------|
| `GET /eligible` | User's eligible collateral with staleness warnings |
| `GET /reservations` | List reservations with optional status filter |
| `GET /margin-status` | LTV health with margin call (80%) / liquidation (90%) thresholds |
| `POST /reserve` | Reserve collateral (requires Idempotency-Key) |
| `POST /release` | Release a reservation (requires Idempotency-Key) |

Greedy multi-asset allocation: USDC → USDT → BTC → ETH → SOL.
Stablecoin LTV: 0.95. Volatile asset LTV: 0.65.

#### Spending Power Engine
- **`Backend/api/app/services/spending_power_engine.py`** — Flash LTV calculator
- **`Backend/api/app/schemas/spending_power.py`** — Models for results, route decisions

Flash LTV formula:
```
eligible_collateral_value × ltv_ratio
  − pending_auth_holds
  − outstanding_debt
  − reserve_buffer (5%)
  = available_crypto_spending_power

total_spending_power = cash_balance + available_crypto_spending_power
```

Route decision: cash-first → hybrid (all cash + crypto remainder) → crypto_backed → decline.
Parallel data loading via `asyncio.gather`. Stale price handling (>5min = warning, >15min = excluded, stale = 50% haircut).

#### POS Terminal Application
- **`pos/`** — Complete NFC reader interface for ACR122U USB reader

| File | Purpose |
|------|---------|
| `reader.py` | Real ACR122U reader via PC/SC, reads UIDs via GET DATA APDU (`FF CA 00 00 00`), buzzer/LED control |
| `demo_reader.py` | Simulated reader for testing without hardware (4 demo card UIDs) |
| `api_client.py` | Async httpx client matching gethr envelope pattern, 15s timeout |
| `terminal.py` | Rich terminal UI: amount input, tap wait with spinner, auth result display, session history |
| `main.py` | CLI entry: `--demo` mode, `--clear ID`, `--reverse ID`, `--health` |
| `requirements.txt` | pyscard, httpx, python-dotenv, rich |

### Mobile App Hardening

| Fix | File | Details |
|-----|------|---------|
| Error boundary | `components/ErrorBoundary.tsx` | Class component with Try Again / Restart App / Go Home. Reports errors to backend in production. Wraps root layout. |
| Offline persistence | `lib/queryClient.ts` + `app/_layout.tsx` | `PersistQueryClientProvider` with AsyncStorage. 24h maxAge. Excludes auth/health/me/session queries. 1s write throttle. |
| Health polling | `lib/network.ts` | Replaced 30s setInterval with foreground-only + exponential backoff (30s base, 5min cap, 20% jitter). Resets on success/foreground/reconnect. |
| Infinite query cap | `hooks/useTransactions.ts` | Added `maxPages: 10` (200 transactions max in memory). |

New dependencies installed: `@tanstack/react-query-persist-client`, `@tanstack/query-async-storage-persister`.

### Test Results
- Backend: **2047 passing** (zero regressions)
- Mobile: TypeScript compiles clean (zero errors)
- All new modules import successfully
- All 122 API routes registered correctly

### MVP Routes Summary

| Category | Endpoint | Status |
|----------|----------|--------|
| POS | `POST /api/v1/pos/tap-authorize` | NEW |
| POS | `POST /api/v1/pos/clear` | NEW |
| POS | `POST /api/v1/pos/reverse` | NEW |
| Collateral | `GET /api/v1/collateral/eligible` | NEW |
| Collateral | `GET /api/v1/collateral/reservations` | NEW |
| Collateral | `GET /api/v1/collateral/margin-status` | NEW |
| Collateral | `POST /api/v1/collateral/reserve` | NEW |
| Collateral | `POST /api/v1/collateral/release` | NEW |
| Dashboard | `GET /api/v1/dashboard` | Previous session |
| Spending Power | `GET /api/v1/spending-power` | Existing |
| Transactions | `GET /api/v1/transactions` | Existing |
| Credit | `GET /api/v1/credit/positions` | Existing |

---

## 22. Stablecoin Flash Lending & Collateral Management

### How Flash LTV Works (the crypto story)

When a user taps their NFC card and **cash balance isn't enough**, the system automatically opens a crypto-backed credit line:

```
User taps $500 at coffee shop
  ↓
Cash balance: $100 (not enough)
  ↓
Spending Power Engine calculates:
  BTC holdings: 0.5 BTC × $80,000 = $40,000
  LTV ratio: 65%
  Eligible: $40,000 × 0.65 = $26,000
  − pending holds: $0
  − outstanding debt: $0
  − reserve buffer (5%): $2,000
  = $24,000 crypto spending power
  ↓
Total spending power: $100 cash + $24,000 crypto = $24,100
  ↓
Route decision: HYBRID
  Cash portion: $100
  Crypto portion: $400 (backed by ~0.0077 BTC reserved)
  ↓
Approved → collateral reserved → ledger written → POS shows approved
  ↓
User now has:
  $400 debt (credit position)
  0.0077 BTC locked as collateral
  ↓
Repays $400 → collateral released → position closed
```

### LTV Configuration

| Asset | Type | LTV Ratio | Priority |
|-------|------|-----------|----------|
| USDC | Stablecoin | 95% | 1 (first used) |
| USDT | Stablecoin | 95% | 2 |
| BTC | Volatile | 65% | 3 |
| ETH | Volatile | 65% | 4 |
| SOL | Volatile | 65% | 5 |

**Reserve buffer:** 5% base, increases with volatility:
- Asset 24h change >10%: +5%
- Asset 24h change >20%: +10%
- LTV utilization >80%: +3%
- Multiple active positions: +2%
- Capped at 50%

### Margin Health Thresholds

| Threshold | LTV | What Happens |
|-----------|-----|-------------|
| Healthy | < 80% | Normal operation |
| Margin Call | 80% | Warning notification (not yet enforced) |
| Liquidation | 90% | Auto-liquidation (not yet enforced — placeholder) |

### Credit Position Lifecycle

```
TAP APPROVED (crypto route)
  ↓
CREATE credit_position (status: ACTIVE, amount: $400)
  ↓ write CREDIT_DRAW ledger journal
RESERVE collateral (0.0077 BTC)
  ↓ write collateral_reservations record
  ↓ write collateral_events audit entry
  ↓
USER REPAYS (partial or full)
  ↓ write REPAYMENT ledger journal
  ↓ update outstanding_amount
  ↓
FULLY REPAID (outstanding = $0)
  ↓ status → REPAID
  ↓ RELEASE collateral
  ↓ write COLLATERAL_RELEASE journal
  ↓ write collateral_events audit entry
DONE
```

### Stablecoin-Specific Behavior

Stablecoins (USDC, USDT) are **preferred collateral** because:
1. **95% LTV** vs 65% for volatile — less over-collateralization needed
2. **First in priority** — system uses stablecoins before BTC/ETH
3. **No volatility haircut** — stablecoins skip the reserve buffer increase for price swings
4. **No stale price risk** — $1 peg is assumed stable (still checked, but rarely triggers warnings)

**Example:** User has $1,000 USDC + 0.1 BTC ($8,000)
- USDC contribution: $1,000 × 0.95 = $950
- BTC contribution: $8,000 × 0.65 - 5% buffer = $4,940
- Total crypto spending power: $5,890

For a $900 purchase with $0 cash:
- Route: crypto_backed
- Uses: $947 USDC first (covers $900 at 95% LTV)
- BTC: untouched
- Collateral: 947 USDC locked

### Services Involved

| Service | File | Role |
|---------|------|------|
| SpendingPowerEngine | `services/spending_power_engine.py` | Calculates flash LTV, determines route |
| CollateralService | `services/collateral_service.py` | Reserves/releases/settles collateral |
| CreditService | `services/credit_service.py` | Manages debt positions + repayments |
| AIOptimizer | `services/ai_optimizer.py` | Recommends route + reserve buffer |
| PaymentDecisionEngine | `services/payment_engine.py` | Final approve/decline authority |
| LedgerV2Service | `services/ledger_v2_service.py` | Double-entry journal posting |

### API Endpoints for Lending

| Endpoint | Purpose |
|----------|---------|
| `GET /api/v1/credit/positions` | List user's active debts |
| `GET /api/v1/credit/positions/{id}` | Debt detail with repayments + collateral |
| `POST /api/v1/repayments/create` | Process repayment |
| `GET /api/v1/repayments` | Repayment history |
| `GET /api/v1/collateral/eligible` | User's eligible collateral with LTV |
| `GET /api/v1/collateral/margin-status` | Current LTV health |
| `GET /api/v1/collateral/reservations` | Active collateral locks |
| `GET /api/v1/spending-power` | Total spending power (cash + crypto) |

### What's Real vs Placeholder

| Component | Status | Notes |
|-----------|--------|-------|
| Flash LTV calculation | REAL | Rule-based, uses live CoinGecko prices |
| Collateral reservation | REAL | DB records, multi-asset allocation |
| Credit position lifecycle | REAL | Full create → repay → close with ledger |
| Stablecoin priority ordering | REAL | USDC → USDT → BTC → ETH → SOL |
| Margin health detection | REAL | Detects 80%/90% thresholds |
| On-chain collateral lock | PLACEHOLDER | DB records only, no smart contract |
| Circle stablecoin transfers | PLACEHOLDER | Stub returns fake data |
| Margin call enforcement | PLACEHOLDER | Detects but doesn't auto-liquidate |
| Interest accrual | NOT BUILT | Currently 0% — no interest logic |
| Liquidation execution | NOT BUILT | Threshold detected, no action taken |

### Blockchain Backend Interface (for separate team)

The CollateralService exposes a clean interface that the blockchain team will implement:

```python
# What our backend calls:
collateral_service.reserve_collateral(user_id, auth_id, usd_amount, preferred_assets)
collateral_service.release_collateral(reservation_id, reason)
collateral_service.settle_collateral(reservation_id, credit_position_id)
collateral_service.check_margin(user_id)

# What the blockchain team needs to implement behind these:
# - On-chain escrow lock/unlock
# - Smart contract for collateral management
# - Multi-chain wallet balance reads
# - Settlement finality confirmation
```

---

## 23. E2E Integration & Schema Fixes (Session — 2026-03-10)

### What Was Done

Debugged and fixed the full NFC tap-to-pay pipeline from end to end. The MVP built in Session 3 had the architecture right but multiple schema mismatches between the code and the actual Supabase database prevented it from working.

### Bugs Fixed

| # | Bug | Root Cause | Fix |
|---|-----|-----------|-----|
| 1 | `_load_user_state()` crashed entire pipeline on any single query failure | `asyncio.gather()` with no error isolation | Wrapped each of 8 queries in `_safe()` helper with try/except, returns defaults |
| 2 | `_write_auth_record` inserted `card_ref` (NFC UID string) into `card_id` (UUID FK) | Code assumed card_ref was always a UUID | Added `card_id` param, resolved card UUID from `_resolve_user_from_card()` |
| 3 | `_write_auth_record` inserted non-existent columns: `terminal_id`, `decline_code`, `cash_portion`, `crypto_portion` | Columns never existed in migration 004 schema | Moved to `metadata` JSONB field |
| 4 | `_resolve_user_from_card` tried `cards.id = '04:A1:B2:C3:D4:E5:F6'` (NFC UID → UUID column) | No UUID validation before querying | Added `_is_uuid()` check; NFC UIDs go to `nfc_card_mappings` first |
| 5 | `card_controls.categories_allowed = ['all']` treated literally | `'5411' not in ['all']` → always declined | Added `'all' not in allowed` bypass check |
| 6 | `payment_authorizations.status = 'reversed'` violates CHECK constraint | Migration 009 ALTER may not have been applied | Use `'voided'` (in original 004 constraint) |
| 7 | `payment_clearing_events` insert used wrong columns: `amount`, `status`, `settled_at` | Schema has `cleared_amount`, `authorized_amount`, `cleared_at` | Mapped to correct column names |
| 8 | `pos_terminals` filtered by `status: 'active'` | Table has `is_active` boolean, not `status` text | Changed to `is_active: True` |
| 9 | `accounts` filtered by `status: 'active'` | Table has no `status` column | Removed status filter |
| 10 | Reverse endpoint tried to insert into `payment_reversals` | Table doesn't exist | Store as `payment_clearing_events` with `clearing_type = 'reversal'` |

### Files Modified

| File | Changes |
|------|---------|
| `app/services/payment_engine.py` | Fault-tolerant `_safe()` wrapper for parallel queries, NFC UID → UUID card resolution, detailed state logging |
| `app/routers/pos.py` | `_is_uuid()` helper, `_resolve_user_from_card` NFC-first resolution, `_write_auth_record` card_id param + metadata storage, clear/reverse column fixes |
| `app/services/card_service.py` | `categories_allowed = ['all']` bypass |

### Verified E2E Flows

All tested via curl against live Supabase:

```
NFC Tap → Authorize → Approve (cash route, $42.50)  ✅
NFC Tap → Authorize → Clear (settlement)             ✅
Card ID → Authorize → Approve → Reverse (void)       ✅
Idempotency (duplicate tap_id returns cached result)  ✅
Declined (unknown card)                               ✅
```

### Test Results

- **Backend: 2047 tests passing** (zero regressions)
- All 3 POS endpoints operational: tap-authorize, clear, reverse
- NFC UID resolution working through `nfc_card_mappings` table
- Spending power calculation: cash $16,616 + crypto positions loaded correctly
- Ledger journals posted correctly (auth_hold, auth_release, clearing)

Currently these methods work with DB records. When the blockchain backend is ready, the internal implementation swaps from DB-only to DB + on-chain without changing the interface.

---

## 24. Platform Hardening & Architecture Cleanup (Session — 2026-03-10/11)

### Overview

Full-stack debugging, connection fixes, UI polish, legacy service consolidation, demo GUI enhancements, and architectural cleanup based on external architecture review.

### Connection Fixes (Root Cause: Port Mismatch)

All apps were pointing to port **8001** but the backend runs on **8000**.

| File | Change |
|------|--------|
| `gethrmain/vite.config.ts` | Proxy target `8001` → `8000` for `/api` and `/health` |
| `gethrapp/.env` | `EXPO_PUBLIC_API_URL` → `http://localhost:8000` |
| `gethrapp/lib/api.ts` | Hardcoded fallback `8001` → `8000` |
| `Backend/apps/admin/.env` | `API_BASE_URL` → `http://localhost:8000` |
| `Backend/apps/admin/src/lib/api.ts` | Fallback `8001` → `8000` |
| `Backend/apps/admin/src/lib/auth.server.ts` | Fallback `8001` → `8000` |
| `Backend/apps/admin/next.config.js` | Rewrite proxy fallback `8001` → `8000` |

### Auth Fix

| File | Change |
|------|--------|
| `Backend/api/app/integrations/supabase_client.py` | `email_confirm: False` → `True` in `create_auth_user()`. Users couldn't log in after signup because Supabase blocks `sign_in_with_password` for unconfirmed emails. |

### Spending Power 500 Fix

| File | Change |
|------|--------|
| `Backend/api/app/services/spending_power_service.py` | Removed `"status": "active"` filter on `accounts` table (column doesn't exist). Added None guard for `get_asset_config()` result to prevent `AttributeError`. |

### UI Fixes (Logo Brightness)

| File | Change |
|------|--------|
| `gethrmain/components/Header.tsx` | Removed radial gradient glow behind logo. Changed color to `rgba(200,168,64,0.75)`. Reduced text-shadow. |
| `gethrmain/src/pages/LoginPage.tsx` | Same logo toning. Removed unused `GOLD_LIGHT`. |
| `gethrmain/src/pages/SignupPage.tsx` | Same logo toning. Fixed reference to removed `GOLD_LIGHT` in success state. |
| `gethrmain/components/sections/HeroSection.tsx` | Reduced vignette from `0.72` to `0.45`. Increased descriptor text opacity from `0.28` to `0.48`. |

### Legacy Service Consolidation

**Problem:** Dual `PaymentService` + `PaymentV2Service` and `LedgerService` + `LedgerV2Service` create confusion and risk of importing the wrong one.

**Solution (non-destructive):**

| Action | Detail |
|--------|--------|
| Created `app/services/_legacy/` | Directory with `__init__.py` explaining canonical services |
| Copied legacy files to `_legacy/` | `payment_service.py`, `ledger_service.py` preserved as reference |
| Added deprecation warnings | `DeprecationWarning` in `__init__()` of both legacy services |
| Updated docstrings | Both legacy files now say "DEPRECATED" at top |
| Added comment in router | `transactions.py` import of `PaymentService` marked as deprecated |

**Canonical service map:**
- `PaymentV2Service` (payment_v2_service.py) — all payment operations
- `LedgerV2Service` (ledger_v2_service.py) — all ledger operations
- `PaymentEngine` (payment_engine.py) — NFC tap-to-pay pipeline (distinct system, not a duplicate)

### Demo/Simulation Code Isolation

| Action | Detail |
|--------|--------|
| Renamed `gethrmain/src/lib/sim/` → `demo-only/` | Clearly marks demo-only code, not imported by any production path |
| Added deprecation comment to `gethrapp/lib/supabase.ts` | Canonical path is `lib/api.ts` → Backend API → Supabase. Direct Supabase client is legacy, kept only for auth bootstrap. |

### POS Demo GUI Enhancements

| Feature | Detail |
|---------|--------|
| **NFC Simulation Checkbox** | Setup tab → NFC mapper card → "Enable NFC Simulation" checkbox. Auto-fills simulated UID, switches Terminal to manual mode. |
| **One-Click Auto Setup** | Setup tab → Fund Account card → "Auto Setup & Go" button. Creates profile + card + NFC mapping + $1000 fund + enables NFC sim + switches to Terminal tab. All in one click. |
| **Scrollable Setup Tab** | Setup tab wrapped in scrollable canvas so all 6 cards are visible regardless of window size. |
| **Lambda Exception Bug Fix** | Fixed 7 instances of `lambda: ... str(e)` where Python 3.13 deletes exception variable after `except` block. Changed to `lambda m=msg: ...` pattern. |

### All Dashboard Endpoints Verified

14/14 dashboard endpoints return `ok: true`:
```
auth/me, cards, transactions, accounts, spending-power, spending-power/explain,
rewards/balance, rewards/history, rewards/offers, wallets, assets/positions,
assets/prices, accounts/connections, dashboard
```

### Test Credentials

| Account | Email | Password | Role |
|---------|-------|----------|------|
| Admin/Demo | `demo@gethr.app` | `gethr2026` | admin |

### Test Results

- **Backend: 2,047 tests passing** (zero regressions after all changes)
- **Website: 30+ tests passing**

### Files Modified (Full List)

| File | Type |
|------|------|
| `gethrmain/vite.config.ts` | Connection fix |
| `gethrapp/.env` | Connection fix |
| `gethrapp/lib/api.ts` | Connection fix + fallback URL |
| `gethrapp/lib/supabase.ts` | Deprecation comment |
| `Backend/apps/admin/.env` | Connection fix |
| `Backend/apps/admin/src/lib/api.ts` | Connection fix |
| `Backend/apps/admin/src/lib/auth.server.ts` | Connection fix |
| `Backend/apps/admin/next.config.js` | Connection fix |
| `Backend/api/app/integrations/supabase_client.py` | Auth fix (email_confirm) |
| `Backend/api/app/services/spending_power_service.py` | 500 error fix |
| `Backend/api/app/services/payment_service.py` | Deprecation warning added |
| `Backend/api/app/services/ledger_service.py` | Deprecation warning added |
| `Backend/api/app/services/_legacy/__init__.py` | New — package docstring |
| `Backend/api/app/services/_legacy/payment_service.py` | New — legacy copy |
| `Backend/api/app/services/_legacy/ledger_service.py` | New — legacy copy |
| `Backend/api/app/routers/transactions.py` | Deprecation comment on import |
| `gethrmain/components/Header.tsx` | Logo brightness |
| `gethrmain/src/pages/LoginPage.tsx` | Logo brightness |
| `gethrmain/src/pages/SignupPage.tsx` | Logo brightness + GOLD_LIGHT fix |
| `gethrmain/components/sections/HeroSection.tsx` | Vignette + text opacity |
| `gethrmain/src/lib/sim/` → `demo-only/` | Renamed |
| `pos/demo_gui.py` | NFC sim, auto-setup, scroll, lambda bug fixes |
| `PLATFORM_GUIDE.md` | New — comprehensive ops guide |

### Architecture Review — Acknowledged Issues & Status

Based on external architecture review, here is the current status:

| Issue | Status | Notes |
|-------|--------|-------|
| Legacy/V2 service duplication | **Mitigated** | Deprecated with warnings, copies in `_legacy/`, canonical services documented |
| Mixed DB access path (REST vs direct Postgres) | **Acknowledged** | Currently all via Supabase REST. Direct Postgres recommended for financial-critical writes pre-production |
| Simulation code near production | **Fixed** | Renamed to `demo-only/`, isolated from production imports |
| No dedicated worker layer | **Not yet** | Needed for: price refresh, margin checks, webhook retries, reconciliation |
| 4 stub integrations | **Acknowledged** | Stripe, Plaid, Circle, Compliance return fake data |
| Service-role key used broadly | **Acknowledged** | Server-side only. All access goes through `SupabaseRepository`. Never exposed to frontends |
| Financial atomicity gaps | **Acknowledged** | Journal-based but not truly atomic across systems. Need outbox pattern + DB transactions for production |
| Missing DB indexes | **Not yet** | Need indexes on `payment_authorizations(user_id, status)`, `nfc_card_mappings(uid)`, `transactions(user_id, created_at)` |
| No feature flags | **Not yet** | Recommended for: live POS auth, collateral reserve, AI recommendation, compliance strictness |
| Admin auth separation | **Partial** | Admin uses same JWT + middleware role check. Separate cookie namespace exists. No MFA yet |
| Secrets in git history | **Acknowledged** | `.env` gitignored now but history needs purge + key rotation |
| No reconciliation jobs | **Not yet** | Need script to check ledger balances, orphan holds, dangling collateral |
| POS terminal rotation/disable | **Not yet** | Currently static API keys. Need rotation flow + per-terminal rate limit |

### Pre-NFC Priority Checklist

1. [x] Build POS demo GUI with NFC simulation
2. [x] Clean legacy/V2 backend duplication
3. [x] Isolate demo/sim code from real runtime
4. [ ] Add worker + reconciliation jobs
5. [ ] Add race-condition + partial-failure tests
6. [ ] Add DB indexes for query-heavy tables
7. [ ] Add feature flags
8. [ ] Add demo seeding script (one command for full test environment)

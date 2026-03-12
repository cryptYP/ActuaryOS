# gethr Revenue Model

## Revenue Streams

### 1. Per-Transaction Fee: 1.5%

Charged on the non-cash portion of every card tap or transfer.

```
User spends $100 at a merchant using SOL collateral:
  - gethr fee:    $1.50  (1.5%)
  - Merchant pays: standard interchange (~1.5-2.0% to acquirer/network)
  - User pays:     $101.50 effective cost

Compare to credit card:
  - Merchant pays: 2.0-3.3% interchange
  - User pays:     0% if paid on time, 15-30% APR if carried
```

**Why 1.5% works:**
- Lower than credit card interchange (2-3.3%), so merchants prefer it
- Higher than debit interchange (~0.5%), so our revenue is healthy
- No interest revenue needed because the model is collateral-backed, not debt-backed

### 2. DEX Spread Capture: ~0.05%

When settling non-USDC crypto, we route through Jupiter aggregator. We capture a small spread:

```
Jupiter best route for 1 SOL → USDC:
  Market mid-price:  $150.00
  Jupiter output:    $149.95  (0.03% slippage to LPs)
  gethr captures:    $0.075   (0.05% spread)
  User receives:     $149.875 net
```

At scale (1000 swaps/day, avg $200):
- Daily: $100
- Monthly: $3,000
- Annual: $36,000

Small but compounds at scale. And it is pure margin -- no COGS.

### 3. Interest Income: 0% Today, Variable Later

**Phase 1 (Launch):** 0% interest on all collateral-backed spending. This is the marketing hook -- "zero interest, forever, on collateralized spending."

**Phase 2 (6-12 months):** Introduce optional credit lines with variable interest for **uncollateralized** portions (enabled by KYC credit tiers):

| Credit Tier | Uncollateralized Limit | Interest Rate |
|-------------|------------------------|---------------|
| Premium     | Up to $10,000          | 5-8% APR      |
| Standard    | Up to $2,000           | 8-12% APR     |
| Basic       | Up to $500             | 12-15% APR    |
| None        | $0                     | N/A            |

Revenue projection at 100K users, 20% using uncollateralized credit, avg $1,000 balance:
- Outstanding: $20,000,000
- At 10% avg APR: $2,000,000/year interest income

### 4. Staking Yield Pass-Through (Future)

For users who collateralize with stakeable assets (SOL, ETH):

```
User deposits 10 SOL as collateral ($1,500 value)
  SOL staking yield: ~6.5% APY
  Annual yield:      $97.50
  gethr keeps:       10% ($9.75)
  User receives:     90% ($87.75)
```

At $50M total staked collateral:
- Annual staking yield: $3,250,000
- gethr share (10%): $325,000

This is a loyalty feature -- users are incentivized to keep collateral deposited because it earns yield while they spend.

### 5. Premium Tiers (Subscription)

| Tier | Monthly Fee | Benefits |
|------|-------------|----------|
| Free | $0 | 1.5% transaction fee, basic credit tier |
| Plus | $9.99/mo | 1.0% fee, priority settlement, higher limits |
| Pro  | $29.99/mo | 0.75% fee, instant settlement, premium credit tier, API access |

At 100K users:
- 70% free, 20% Plus, 10% Pro
- Monthly subscription: 20,000 x $9.99 + 10,000 x $29.99 = $499,700
- Annual: $5,996,400

---

## Comparison vs Competitors

### vs Acorns (Investing App)

| Metric | Acorns | gethr |
|--------|--------|-------|
| Revenue model | Subscription ($3-12/mo) | Transaction fee + subscription |
| ARPU | ~$50/year | ~$180/year (at $1,000/mo spend) |
| Moat | Round-up investing | Collateral-backed spending |
| Problem | Low engagement, high churn | Sticky (users need card daily) |

### vs Robinhood (Trading + Cash Card)

| Metric | Robinhood | gethr |
|--------|-----------|-------|
| Revenue model | PFOF, interest on cash, Gold subscription | Transaction fees, staking, subscriptions |
| Card revenue | Interchange only (~0.5%) | 1.5% + DEX spread |
| Crypto utility | Hold only | Spend via escrow (no conversion) |
| Edge | Brand, scale | Novel spending model, DeFi yield |

### vs Cash App (Block)

| Metric | Cash App | gethr |
|--------|----------|-------|
| Revenue model | Bitcoin trading spread (~2%), interchange, Afterpay | Transaction fee, staking, subscriptions |
| Crypto spending | Must convert BTC first | Spend via escrow (value throughput) |
| Merchant network | Cash App Pay (limited) | Visa (everywhere) |
| Credit model | Afterpay (BNPL) | Overcollateralized (no debt) |

### vs Traditional Credit Cards

| Metric | Credit Card | gethr |
|--------|-------------|-------|
| Merchant cost | 2.0-3.3% | 1.5% (lower) |
| Consumer cost | 0% if paid monthly, 15-30% APR if carried | 1.5% flat, 0% interest |
| Default risk | 3-5% charge-off rate | ~0% (auto-liquidation) |
| Revenue per $100 | $2.50 avg interchange | $2.05 (fee + spread) |
| Risk model | Unsecured (credit score) | Secured (on-chain collateral) |

---

## Unit Economics

### Per-Transaction Breakdown ($100 card tap, SOL collateral, swap path)

```
Revenue:
  Transaction fee (1.5%):     $1.50
  DEX spread (0.05%):         $0.05
  Interchange share (~0.3%):  $0.30
  Total revenue:              $1.85

Cost:
  Solana tx fees (2 txs):     $0.001
  Jupiter swap gas:           $0.0005
  BIN sponsor fee:            $0.15
  Fraud monitoring:           $0.02
  Infrastructure:             $0.01
  Total cost:                 $0.18

Net margin per transaction:   $1.67 (90.2%)
```

### Projected Annual Revenue by Scale

| Users | Monthly GMV | Annual Revenue | Net Margin |
|-------|-------------|----------------|------------|
| 1,000 | $500K | $111K | $100K |
| 10,000 | $5M | $1.1M | $1.0M |
| 50,000 | $25M | $5.6M | $5.0M |
| 100,000 | $50M | $11.1M | $10.0M |
| 500,000 | $250M | $55.6M | $50.0M |

*Assumes $500/mo avg spend, blended 1.85% take rate, 90% net margin*

### Break-Even Analysis

Fixed monthly costs (estimated):
- Engineering (5 people): $125,000
- Infrastructure: $5,000
- Compliance/Legal: $15,000
- BIN sponsor base fee: $5,000
- Total fixed: $150,000/month

Break-even GMV: $150,000 / 0.0167 = **$8.98M monthly GMV**
Break-even users: ~18,000 users at $500/month average spend

---

## Revenue Flywheel

```
More collateral deposited
        |
        v
Higher spending limits → More transactions → More fee revenue
        |                                            |
        v                                            v
Staking yield on collateral              Fund lower fees / cashback
        |                                            |
        v                                            v
Users keep collateral in              More users attracted
(earning yield while spending)                |
        |                                     v
        +------ FLYWHEEL CONTINUES -----------+
```

The key insight: unlike credit cards (where revenue = interest on debt), gethr's revenue = fee on velocity. The more users spend, the more we earn. And since spending does not deplete their collateral (it is overcollateralized), users can keep spending indefinitely.

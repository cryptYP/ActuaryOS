# How TF Can We Do Debit Card Tap with Crypto?

## The Short Answer

You partner with a **BIN sponsor** (a bank that owns a Visa/Mastercard Bank Identification Number), use their card-issuing platform to mint virtual + physical debit cards, and your backend handles the crypto-to-fiat conversion between the NFC tap and the merchant settlement. The user taps their card; your system sells crypto, settles in USD. The merchant never knows crypto was involved.

---

## 1. BIN Sponsorship: The Gateway

A BIN (Bank Identification Number) is the first 6-8 digits of a card number. You cannot issue cards without one. You do NOT need to become a bank.

### Card-Issuing Platforms (BIN-as-a-Service)

| Platform   | BIN Sponsor        | Card Types           | Crypto-Friendly | Min Volume   |
|------------|--------------------|-----------------------|------------------|--------------|
| **Marqeta**    | Sutton Bank, others | Virtual, Physical, Tokenized | Yes (Coinbase uses them) | Negotiable |
| **Highnote**   | Celtic Bank         | Virtual, Physical     | Yes              | Startup-friendly |
| **Lithic**     | Evolve Bank         | Virtual, Physical     | Yes              | API-first, fast |
| **Galileo**    | Multiple            | Virtual, Physical     | Yes (SoFi uses them) | Enterprise |
| **Stripe Issuing** | Celtic Bank    | Virtual, Physical     | Limited          | Easy integration |

**Recommendation**: Start with **Lithic** or **Highnote** -- both are startup-friendly, have modern APIs, and explicitly support crypto-funded cards. Marqeta is what Coinbase and Block use but requires higher volume commitments.

### What the BIN Sponsor Does

- Holds the banking license (you do not need one)
- Issues the actual Visa/Mastercard credentials
- Handles regulatory compliance at the network level
- You build on top of their API

---

## 2. The NFC Tap-to-Settlement Flow

Here is exactly what happens when a gethr user taps their card at a coffee shop:

```
USER TAPS CARD (< 500ms)
        |
        v
[1] NFC Terminal reads card → sends to Visa/Mastercard network
        |
        v
[2] Visa routes auth request → BIN sponsor (Lithic/Marqeta)
        |
        v
[3] BIN sponsor forwards auth webhook → gethr backend (< 2 seconds)
        |
        v
[4] gethr backend checks:
    - User's collateral reservation balance
    - Current LTV (from PriceMonitor workflow)
    - Spending limits
    - Fraud rules
        |
        v
[5] gethr responds: APPROVE or DECLINE (must respond < 2s)
        |
        v
[6] If APPROVED: terminal shows "APPROVED", user walks away with coffee
        |
        v
[7] ASYNC (next 1-60 seconds): gethr's SettlementFinalizer workflow
    - Sells crypto via Jupiter DEX (or uses USDC directly)
    - Converts to USD
    - Stages funds for settlement
        |
        v
[8] T+1 to T+2: Visa settles with merchant's acquiring bank
    - BIN sponsor's settlement account funds the merchant
    - gethr's USD (from crypto sale) covers the BIN sponsor
```

### Critical Timing

- **Auth decision**: Must happen in < 2 seconds. You CANNOT do a DEX swap during auth.
- **The trick**: You pre-approve based on collateral value, then settle async. The collateral reservation acts as a guarantee.
- **If price drops** between auth and settlement: PriceMonitor handles margin calls. The 80% LTV threshold gives you a 20% buffer.

---

## 3. Apple Pay / Google Pay: It Just Works

Once you issue a card through your BIN sponsor, Apple Pay and Google Pay work **automatically**. Here is why:

### Apple Pay Flow

1. User adds gethr card to Apple Wallet (via in-app provisioning API)
2. Apple contacts Visa → Visa contacts BIN sponsor → BIN sponsor provisions a **Device PAN** (DPAN)
3. The DPAN is stored in the iPhone's Secure Element
4. When user taps (Face ID / Touch ID), the phone transmits the DPAN via NFC
5. From here, the flow is identical to a physical card tap

### Google Pay Flow

Same concept, different tokenization service (Google's TSP instead of Apple's).

### What You Need to Build

- **In-App Provisioning SDK**: Marqeta, Lithic, and Highnote all provide this
- **Push Provisioning**: User taps "Add to Apple Wallet" in your app
- **Lifecycle Management**: Handle card updates, replacements, suspensions

The BIN sponsor handles the token service provider (TSP) integration. You do NOT need to deal with Apple or Google directly.

---

## 4. How Existing Crypto Cards Do It

### Coinbase Card (Visa, via Marqeta)

- User selects which crypto to spend
- On auth: Coinbase checks balance, approves
- On settlement: Coinbase sells the crypto on their exchange, forwards USD
- Revenue: 1% fee on non-stablecoin spends (waived for USDC)
- Cashback: Up to 4% in crypto rewards

### Crypto.com Card (Visa, via various BIN sponsors by region)

- User preloads a "Crypto.com Visa Card" wallet (sells crypto to fiat first)
- Card spends from the fiat wallet
- Staking CRO tokens unlocks higher reward tiers
- Not true real-time crypto spend -- it is a prepaid model

### Fold Card (Visa, via Sutton Bank / Marqeta)

- User loads USD
- Card earns Bitcoin rewards on every purchase
- Spins a "prize wheel" for bonus BTC
- Spend-to-earn model, not spend-from-crypto

### gethr Difference

- **Real-time crypto-to-fiat**: No pre-conversion needed. Crypto value is escrowed at tap time.
- **Multi-collateral**: BTC, ETH, SOL, and stocks via Alpaca. Not just one asset.
- **Escrow-backed lending model**: User keeps upside exposure. If BTC goes up 50% after they get coffee, they still benefit.
- **Lower fees**: 1.5% vs credit card's 2-3.3% interchange.

---

## 5. Steps to Get a Debit Card Live

### Phase 1: BIN Sponsor Agreement (4-8 weeks)

1. Apply to Lithic or Highnote
2. Provide: business plan, compliance docs, AML/KYC program
3. Sign BIN sponsor agreement
4. Get sandbox API access

### Phase 2: Integration (4-6 weeks)

1. Integrate card-issuing API (create cards, manage lifecycle)
2. Build authorization webhook handler (the < 2s decision engine)
3. Implement funding source (your crypto-to-fiat pipeline)
4. Build in-app card management UI
5. Add Apple Pay / Google Pay provisioning

### Phase 3: Compliance (2-4 weeks, parallel)

1. AML/KYC program (you already have this via KycPrivacy workflow)
2. Transaction monitoring
3. SAR (Suspicious Activity Report) filing capability
4. State money transmitter licenses (or rely on BIN sponsor's)

### Phase 4: Testing & Launch (2-4 weeks)

1. Sandbox testing with test cards
2. Limited beta (50-100 users)
3. Full launch

### Total Timeline: 3-5 months from start to first live tap.

---

## 6. Why This Is Better Than BNPL

| Factor | BNPL (Affirm, Klarna) | gethr |
|--------|------------------------|-------|
| **Interest** | 0-36% APR | 0% (collateral-backed) |
| **Credit check** | Hard pull | ZK-KYC, no credit bureau |
| **What happens if you don't pay** | Collections, credit score hit | Collateral liquidated (no credit impact) |
| **Merchant fee** | 3-6% (merchant pays) | 1.5% (merchant pays less) |
| **User upside** | None | Keep asset exposure (if BTC moons, you still own it) |
| **Late fees** | Yes | No (auto-liquidation) |
| **Debt spiral** | Common | Impossible (can't borrow > collateral value) |
| **Available everywhere** | Select merchants | Anywhere Visa is accepted |
| **Settlement** | Complex installment tracking | Single tap, single settlement |

### The Pitch

"BNPL lets you spend money you don't have and charges you interest. gethr lets you use the value you DO have (your crypto) by escrowing it, at 0% interest. If the value drops, we auto-settle. No debt, no interest, no credit score damage."

---

## 7. Revenue Model (Card-Specific)

| Revenue Stream | Rate | On $100 Spend | Notes |
|----------------|------|---------------|-------|
| Interchange fee (from merchant's acquirer) | ~0.5-1.0% | $0.50-$1.00 | Split with BIN sponsor |
| gethr transaction fee | 1.5% | $1.50 | Charged to user |
| DEX spread capture | ~0.05% | $0.05 | On Jupiter swaps |
| Float income | Variable | Minimal | On pre-settled funds |
| **Total per transaction** | **~2.0-2.5%** | **$2.00-$2.55** | |

With 10,000 active users spending $500/month each:
- Monthly GMV: $5,000,000
- Monthly revenue: $100,000 - $127,500
- Annual revenue: $1.2M - $1.5M

Scale to 100K users: $12M - $15M annual revenue.

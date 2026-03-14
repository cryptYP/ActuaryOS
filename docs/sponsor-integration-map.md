# Sponsor Integration Map

## XRPL / Ripple

**Integration**: RLUSD payments and payouts on XRPL testnet
- Premium collection via XRPL Payment transactions
- Claims payouts via XRPL Payment transactions
- Escrow creation (mock-first, real XRPL escrow planned)
- All transactions recorded as ChainTransaction entities

**Feature Flag**: `USE_XRPL=true`
**SDK**: `xrpl ^4.4.0`
**Network**: Testnet (`wss://s.altnet.rippletest.net:51233`)

## Liquid Trading (Kinetic Liquid)

**Integration**: Reserve rebalancing and capital deployment
- Quote deployment: get exchange rates for reserve rebalancing
- Execute rebalance: swap between RLUSD/USDC/XRP
- Unwind positions: reverse rebalance operations
- Market snapshots: current asset pricing

**Feature Flag**: `USE_LIQUID=true`
**Status**: Mock-primary with real SDK attempt when configured

## Anthropic (Claude)

**Integration**: AI-powered actuarial reasoning
- Underwriting memos: policy risk analysis
- Reserve analysis: reserve health narratives
- Claims rationale: claim decision explanation
- Scenario narratives: stress test interpretation

**Model**: claude-sonnet-4-20250514
**Feature Flag**: `USE_REAL_AI=true`

## Google (Gemini)

**Integration**: Structured data extraction
- Flight booking feature extraction
- Input data parsing and validation

**Model**: gemini-2.0-flash
**Feature Flag**: `USE_REAL_AI=true`

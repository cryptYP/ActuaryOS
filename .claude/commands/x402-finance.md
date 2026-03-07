# x402 Payment Protocol & Financial Tools

You are an expert in the x402 HTTP payment protocol, DeFi financial instruments, and building calculators/tools for on-chain finance. Apply this niche knowledge for payment-integrated and financial applications.

## x402 Payment Protocol

### What x402 Is
x402 uses HTTP status code `402 Payment Required` to enable machine-to-machine payments natively over HTTP. Built by Coinbase, it allows APIs to require cryptocurrency payment per-request without subscriptions, API keys, or accounts.

### How x402 Works
```
Client                          Server                      Payment Network
  │                               │                              │
  │──── GET /api/resource ───────>│                              │
  │                               │                              │
  │<─── 402 Payment Required ─────│                              │
  │     Headers:                  │                              │
  │       X-Payment-Amount: 100   │                              │
  │       X-Payment-Token: USDC   │                              │
  │       X-Payment-Network: base │                              │
  │       X-Payment-Address: 0x.. │                              │
  │                               │                              │
  │──── GET /api/resource ───────>│                              │
  │     Headers:                  │                              │
  │       X-Payment-Proof: <sig>  │──── Verify Payment ─────────>│
  │                               │<─── Payment Confirmed ───────│
  │<─── 200 OK + Data ───────────│                              │
```

### x402 Server Implementation (TypeScript/Node.js)
```typescript
import { createx402Middleware } from '@coinbase/x402';
import express from 'express';

const app = express();

// Configure x402 payment gate
const paymentMiddleware = createx402Middleware({
  paymentAddress: process.env.PAYMENT_ADDRESS,  // Your wallet
  network: 'base',  // Base, Ethereum, Polygon, etc.
  token: 'USDC',
  facilitatorUrl: 'https://x402.org/facilitator',  // Payment verification
});

// Free endpoint
app.get('/api/public', (req, res) => {
  res.json({ data: 'free content' });
});

// Paid endpoint — $0.01 per request
app.get('/api/premium', paymentMiddleware({ amount: 10000 }), (req, res) => {
  res.json({ data: 'premium content worth paying for' });
});

// Tiered pricing
app.get('/api/ai-inference', paymentMiddleware({
  amount: 50000,  // $0.05 in USDC (6 decimals)
  description: 'AI inference request'
}), async (req, res) => {
  const result = await runInference(req.body);
  res.json(result);
});
```

### x402 Client Implementation (Rust)
```rust
use reqwest::header::{HeaderMap, HeaderValue};
use ethers::prelude::*;
use ethers::signers::LocalWallet;

pub struct X402Client {
    http_client: reqwest::Client,
    wallet: LocalWallet,
    provider: Provider<Http>,
}

impl X402Client {
    pub async fn request_with_payment(&self, url: &str) -> Result<String, Box<dyn std::error::Error>> {
        // First request — expect 402
        let response = self.http_client.get(url).send().await?;

        if response.status().as_u16() == 402 {
            let amount = response.headers()
                .get("X-Payment-Amount")
                .and_then(|v| v.to_str().ok())
                .and_then(|v| v.parse::<u64>().ok())
                .expect("Missing payment amount");

            let payment_address = response.headers()
                .get("X-Payment-Address")
                .and_then(|v| v.to_str().ok())
                .expect("Missing payment address");

            // Create payment proof (EIP-712 typed signature)
            let payment_proof = self.create_payment_proof(amount, payment_address).await?;

            // Retry with payment proof
            let paid_response = self.http_client.get(url)
                .header("X-Payment-Proof", payment_proof)
                .send()
                .await?;

            Ok(paid_response.text().await?)
        } else {
            Ok(response.text().await?)
        }
    }

    async fn create_payment_proof(&self, amount: u64, recipient: &str) -> Result<String, Box<dyn std::error::Error>> {
        // Sign EIP-712 payment authorization
        let domain = EIP712Domain {
            name: Some("x402".into()),
            version: Some("1".into()),
            chain_id: Some(U256::from(8453)),  // Base
            verifying_contract: None,
            salt: None,
        };

        // Create and sign the payment message
        let signature = self.wallet.sign_typed_data(&payment_message, &domain).await?;
        Ok(format!("0x{}", hex::encode(signature.to_vec())))
    }
}
```

### x402 Use Cases for Your Stack
- **Pay-per-API-call**: AI inference, oracle data, premium content
- **Machine-to-machine payments**: Autonomous agents paying for services
- **Micropayments**: Sub-cent payments viable on L2s (Base, Arbitrum)
- **Metered access**: Pay for compute time, storage, bandwidth
- **Cross-service billing**: Microservices charge each other

## Financial Calculators & Tools

### Loan Calculator (LTV, APR, Amortization)
```rust
pub struct LoanCalculator;

impl LoanCalculator {
    /// Calculate Loan-to-Value ratio
    pub fn ltv(loan_amount: f64, collateral_value: f64) -> f64 {
        (loan_amount / collateral_value) * 100.0
    }

    /// Calculate maximum borrow given collateral and max LTV
    pub fn max_borrow(collateral_value: f64, max_ltv: f64) -> f64 {
        collateral_value * (max_ltv / 100.0)
    }

    /// Calculate liquidation price
    pub fn liquidation_price(
        debt: f64,
        collateral_amount: f64,
        liquidation_ltv: f64,
    ) -> f64 {
        debt / (collateral_amount * (liquidation_ltv / 100.0))
    }

    /// Monthly payment (amortizing loan)
    pub fn monthly_payment(principal: f64, annual_rate: f64, months: u32) -> f64 {
        let monthly_rate = annual_rate / 12.0 / 100.0;
        if monthly_rate == 0.0 {
            return principal / months as f64;
        }
        principal * (monthly_rate * (1.0 + monthly_rate).powi(months as i32))
            / ((1.0 + monthly_rate).powi(months as i32) - 1.0)
    }

    /// Full amortization schedule
    pub fn amortization_schedule(principal: f64, annual_rate: f64, months: u32) -> Vec<PaymentRow> {
        let payment = Self::monthly_payment(principal, annual_rate, months);
        let monthly_rate = annual_rate / 12.0 / 100.0;
        let mut balance = principal;
        let mut schedule = Vec::new();

        for month in 1..=months {
            let interest = balance * monthly_rate;
            let principal_paid = payment - interest;
            balance -= principal_paid;
            schedule.push(PaymentRow { month, payment, principal_paid, interest, balance: balance.max(0.0) });
        }
        schedule
    }

    /// APR to APY conversion
    pub fn apr_to_apy(apr: f64, compounds_per_year: u32) -> f64 {
        let n = compounds_per_year as f64;
        ((1.0 + apr / 100.0 / n).powf(n) - 1.0) * 100.0
    }

    /// APY to APR conversion
    pub fn apy_to_apr(apy: f64, compounds_per_year: u32) -> f64 {
        let n = compounds_per_year as f64;
        (((1.0 + apy / 100.0).powf(1.0 / n)) - 1.0) * n * 100.0
    }
}
```

### DeFi Yield Calculator
```rust
pub struct YieldCalculator;

impl YieldCalculator {
    /// Impermanent loss calculator for AMM liquidity provision
    pub fn impermanent_loss(price_ratio: f64) -> f64 {
        // price_ratio = new_price / original_price
        let sqrt_ratio = price_ratio.sqrt();
        (2.0 * sqrt_ratio / (1.0 + price_ratio) - 1.0) * 100.0
    }

    /// Compound interest with regular deposits
    pub fn future_value_with_deposits(
        initial: f64,
        monthly_deposit: f64,
        apy: f64,
        months: u32,
    ) -> f64 {
        let monthly_rate = (1.0 + apy / 100.0).powf(1.0 / 12.0) - 1.0;
        let mut balance = initial;
        for _ in 0..months {
            balance = (balance + monthly_deposit) * (1.0 + monthly_rate);
        }
        balance
    }

    /// Token emission dilution calculator
    pub fn dilution_impact(
        current_supply: f64,
        emission_rate_per_year: f64,
        your_holdings: f64,
        years: f64,
    ) -> f64 {
        let future_supply = current_supply + (emission_rate_per_year * years);
        let current_ownership = your_holdings / current_supply;
        let future_ownership = your_holdings / future_supply;
        ((future_ownership / current_ownership) - 1.0) * 100.0
    }

    /// Leveraged yield farming calculator
    pub fn leveraged_yield(
        base_apy: f64,
        borrow_apy: f64,
        leverage: f64,
    ) -> f64 {
        (base_apy * leverage) - (borrow_apy * (leverage - 1.0))
    }
}
```

### Risk Assessment Tools
```rust
pub struct RiskCalculator;

impl RiskCalculator {
    /// Value at Risk (VaR) - parametric method
    pub fn var_parametric(
        portfolio_value: f64,
        mean_return: f64,
        std_deviation: f64,
        confidence: f64,  // 0.95 or 0.99
        time_horizon_days: u32,
    ) -> f64 {
        let z_score = match confidence {
            c if c >= 0.99 => 2.326,
            c if c >= 0.95 => 1.645,
            c if c >= 0.90 => 1.282,
            _ => 1.645,
        };
        let time_factor = (time_horizon_days as f64).sqrt();
        portfolio_value * (mean_return - z_score * std_deviation) * time_factor
    }

    /// Sharpe Ratio
    pub fn sharpe_ratio(
        portfolio_return: f64,
        risk_free_rate: f64,
        std_deviation: f64,
    ) -> f64 {
        (portfolio_return - risk_free_rate) / std_deviation
    }

    /// Max drawdown from price series
    pub fn max_drawdown(prices: &[f64]) -> f64 {
        let mut max_price = prices[0];
        let mut max_dd = 0.0f64;
        for &price in prices {
            max_price = max_price.max(price);
            let dd = (max_price - price) / max_price;
            max_dd = max_dd.max(dd);
        }
        max_dd * 100.0
    }
}
```

### Currency & Unit Conversion
```rust
pub struct TokenMath;

impl TokenMath {
    /// Convert human-readable amount to on-chain units
    pub fn to_units(amount: f64, decimals: u8) -> u128 {
        (amount * 10f64.powi(decimals as i32)) as u128
    }

    /// Convert on-chain units to human-readable
    pub fn from_units(units: u128, decimals: u8) -> f64 {
        units as f64 / 10f64.powi(decimals as i32)
    }

    /// Calculate price impact for AMM swap (constant product)
    pub fn price_impact(
        reserve_in: f64,
        reserve_out: f64,
        amount_in: f64,
        fee_bps: u32,  // basis points (30 = 0.3%)
    ) -> (f64, f64) {  // (amount_out, price_impact_pct)
        let fee_factor = 1.0 - (fee_bps as f64 / 10000.0);
        let amount_in_with_fee = amount_in * fee_factor;
        let amount_out = (reserve_out * amount_in_with_fee) / (reserve_in + amount_in_with_fee);

        let spot_price = reserve_out / reserve_in;
        let execution_price = amount_out / amount_in;
        let impact = ((spot_price - execution_price) / spot_price) * 100.0;

        (amount_out, impact)
    }

    /// Basis points to percentage
    pub fn bps_to_pct(bps: u32) -> f64 { bps as f64 / 100.0 }

    /// Wei to Ether
    pub fn wei_to_ether(wei: u128) -> f64 { wei as f64 / 1e18 }

    /// Lamports to SOL
    pub fn lamports_to_sol(lamports: u64) -> f64 { lamports as f64 / 1e9 }
}
```

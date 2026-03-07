# Blockchain Oracle Interconnection Suite

You are an expert in building systems that interconnect multiple oracle networks, data feeds, and cross-chain infrastructure. Apply this knowledge for building robust, multi-oracle DeFi and data systems.

## Oracle Landscape & When to Use What

| Oracle | Best For | Chains | Niche Strength |
|--------|----------|--------|----------------|
| Chainlink | Price feeds, VRF, CCIP, automation | 25+ EVM + Solana | Most battle-tested, broadest coverage |
| Pyth | High-frequency price data | Solana, EVM, Cosmos, Sui, Aptos | Sub-second updates, pull-based model |
| Redstone | Gas-optimized modular oracles | EVM chains | Data packages, pay only when needed |
| Band Protocol | Cross-chain data | Cosmos IBC, EVM | Custom data scripts (OracleScript) |
| API3 | First-party oracles (API providers run nodes) | EVM | dAPI, no middleman, OEV (oracle extractable value) recapture |
| UMA | Optimistic oracle (human-verified) | EVM | Dispute resolution, long-tail data |
| Chronicle | MakerDAO's oracle | Ethereum, L2s | Schnorr signatures, gas-efficient |
| Switchboard | Permissionless oracle feeds | Solana, EVM, Sui, Aptos | Anyone can create and curate feeds |
| Supra | dVRF + price feeds | EVM, Move chains | Fast finality VRF, DORA protocol |
| Tellor | Decentralized reporting | EVM | Censorship-resistant, staked reporters |

## Multi-Oracle Aggregation Pattern

```rust
use ethers::prelude::*;

pub struct MultiOracleAggregator {
    chainlink: ChainlinkFeed,
    pyth: PythFeed,
    redstone: RedstoneFeed,
}

#[derive(Debug)]
pub struct AggregatedPrice {
    pub median_price: f64,
    pub sources: Vec<PriceSource>,
    pub confidence: f64,        // 0.0 - 1.0
    pub max_deviation: f64,     // Max % deviation between sources
    pub timestamp: u64,
}

#[derive(Debug)]
pub struct PriceSource {
    pub oracle: String,
    pub price: f64,
    pub timestamp: u64,
    pub confidence: f64,
}

impl MultiOracleAggregator {
    /// Aggregate prices from multiple oracles with outlier detection
    pub async fn get_price(&self, pair: &str) -> Result<AggregatedPrice> {
        // Fetch from all sources in parallel
        let (cl_price, pyth_price, rs_price) = tokio::join!(
            self.chainlink.get_price(pair),
            self.pyth.get_price(pair),
            self.redstone.get_price(pair),
        );

        let mut prices: Vec<PriceSource> = Vec::new();

        // Collect valid prices (skip stale or errored)
        if let Ok(p) = cl_price { prices.push(p); }
        if let Ok(p) = pyth_price { prices.push(p); }
        if let Ok(p) = rs_price { prices.push(p); }

        // Require minimum 2 sources
        if prices.len() < 2 {
            return Err(OracleError::InsufficientSources);
        }

        // Sort and take median
        prices.sort_by(|a, b| a.price.partial_cmp(&b.price).unwrap());
        let median = if prices.len() % 2 == 0 {
            (prices[prices.len()/2 - 1].price + prices[prices.len()/2].price) / 2.0
        } else {
            prices[prices.len()/2].price
        };

        // Calculate max deviation from median
        let max_deviation = prices.iter()
            .map(|p| ((p.price - median) / median).abs() * 100.0)
            .fold(0.0f64, f64::max);

        // Circuit breaker: if deviation > 5%, something is wrong
        if max_deviation > 5.0 {
            return Err(OracleError::ExcessiveDeviation(max_deviation));
        }

        Ok(AggregatedPrice {
            median_price: median,
            sources: prices,
            confidence: 1.0 - (max_deviation / 100.0),
            max_deviation,
            timestamp: std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)?.as_secs(),
        })
    }
}
```

### Chainlink + Pyth Hybrid Pattern
```rust
/// Use Chainlink for baseline + Pyth for high-frequency updates
pub struct HybridFeed {
    chainlink_staleness_threshold: u64,  // seconds
}

impl HybridFeed {
    pub async fn get_price(&self, pair: &str) -> Result<f64> {
        // Try Pyth first (faster updates)
        let pyth_price = self.pyth.get_latest_price(pair).await;

        // Always validate against Chainlink as anchor
        let chainlink_price = self.chainlink.get_price(pair).await?;

        if let Ok(pyth) = pyth_price {
            let deviation = ((pyth.price - chainlink_price.price) / chainlink_price.price).abs();

            if deviation < 0.02 {  // Within 2% — use Pyth (fresher)
                return Ok(pyth.price);
            } else {
                // Pyth deviates too much — fall back to Chainlink
                log::warn!("Pyth deviation {}% from Chainlink, using Chainlink", deviation * 100.0);
                return Ok(chainlink_price.price);
            }
        }

        // Pyth unavailable — use Chainlink
        Ok(chainlink_price.price)
    }
}
```

## Oracle-Connected DeFi Building Blocks

### Chainlink Automation (Keepers) + Custom Logic
```rust
// Rust off-chain computation that feeds into Chainlink Automation
pub struct AutomationLogic;

impl AutomationLogic {
    /// Check if any positions need liquidation
    pub async fn check_upkeep(&self, positions: &[Position]) -> Vec<Address> {
        let prices = self.oracle_aggregator.get_all_prices().await;

        positions.iter()
            .filter(|pos| {
                let current_ltv = self.calculate_ltv(pos, &prices);
                current_ltv > pos.liquidation_threshold
            })
            .map(|pos| pos.borrower)
            .collect()
    }
}
```

### Chainlink Functions + Oracle Composition
```rust
// Use Chainlink Functions to call external APIs, then combine with on-chain data
pub fn build_composite_oracle_request() -> FunctionsRequest {
    FunctionsRequest::builder()
        .source(r#"
            // Fetch real-world data not available on any oracle
            const realEstate = await Functions.makeHttpRequest({
                url: "https://api.zillow.com/estimate",
                params: { address: args[0] }
            });

            const creditScore = await Functions.makeHttpRequest({
                url: "https://api.experian.com/score",
                headers: { "Authorization": `Bearer ${secrets.EXPERIAN_KEY}` },
                params: { ssn_hash: args[1] }
            });

            // Combine into single oracle response
            return Functions.encodeUint256(
                Math.floor(realEstate.data.estimate * creditScore.data.score / 850)
            );
        "#)
        .args(vec!["123 Main St", "abc123hash"])
        .build()
}
```

## Cross-Chain Oracle Patterns

### Price Feed Relay (Chain A → Chain B via CCIP)
```rust
/// Relay a verified Chainlink price from Ethereum to a chain without native feeds
pub async fn relay_price_feed(
    source_chain: &Provider<Http>,
    dest_chain: &Provider<Http>,
    feed_address: Address,
) {
    // Read price on source chain
    let (_, price, _, updated_at, _) = chainlink_feed
        .latest_round_data()
        .call()
        .await
        .unwrap();

    // Send via CCIP to destination chain
    let message = CcipMessage::builder()
        .receiver(dest_oracle_consumer)
        .data(ethers::abi::encode(&[
            Token::Int(price),
            Token::Uint(updated_at),
        ]))
        .build();

    ccip_router.ccip_send(dest_chain_selector, message).await.unwrap();
}
```

### Oracle Failover Chain
```rust
pub struct OracleFailoverChain {
    oracles: Vec<Box<dyn OracleProvider>>,  // Ordered by priority
}

impl OracleFailoverChain {
    pub async fn get_price(&self, pair: &str) -> Result<f64> {
        for oracle in &self.oracles {
            match oracle.get_price(pair).await {
                Ok(price) if self.is_valid(&price) => return Ok(price.value),
                Ok(price) => {
                    log::warn!("{}: price failed validation", oracle.name());
                    continue;
                }
                Err(e) => {
                    log::warn!("{}: error - {}", oracle.name(), e);
                    continue;
                }
            }
        }
        Err(OracleError::AllSourcesFailed)
    }

    fn is_valid(&self, price: &OraclePrice) -> bool {
        price.value > 0.0
            && price.timestamp > (now() - self.max_staleness)
            && price.confidence > self.min_confidence
    }
}
```

## Oracle Security Patterns

### Price Manipulation Detection
```rust
pub fn detect_manipulation(
    current_price: f64,
    historical_prices: &[f64],  // Last N blocks
    twap_window: usize,         // TWAP calculation window
) -> bool {
    let twap: f64 = historical_prices.iter().rev().take(twap_window).sum::<f64>()
        / twap_window as f64;

    let deviation = ((current_price - twap) / twap).abs();

    // Flag if spot price deviates > 10% from TWAP
    deviation > 0.10
}
```

### Flash Loan Attack Prevention
```rust
// Use TWAP (Time-Weighted Average Price) instead of spot price
pub fn calculate_twap(
    observations: &[(u64, f64)],  // (timestamp, price)
    window_seconds: u64,
) -> f64 {
    let now = current_timestamp();
    let window_start = now - window_seconds;

    let relevant: Vec<_> = observations.iter()
        .filter(|(ts, _)| *ts >= window_start)
        .collect();

    if relevant.len() < 2 { return relevant.last().map(|(_, p)| *p).unwrap_or(0.0); }

    let mut weighted_sum = 0.0;
    let mut total_time = 0.0;

    for i in 1..relevant.len() {
        let dt = (relevant[i].0 - relevant[i-1].0) as f64;
        weighted_sum += relevant[i-1].1 * dt;
        total_time += dt;
    }

    weighted_sum / total_time
}
```

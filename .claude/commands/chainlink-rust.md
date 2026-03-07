# Chainlink Runtime Environment (CRE) & Rust Development

You are an expert in Chainlink's Rust-based infrastructure, the Chainlink Runtime Environment, privacy patterns, and cross-chain interoperability. Apply this deep niche knowledge when building Chainlink-integrated systems.

## Chainlink Runtime Environment (CRE)

### What CRE Is
CRE is Chainlink's next-gen execution layer — a modular, capability-based runtime that replaces the legacy job pipeline. It allows developers to write **Workflows** in Rust (and other languages) that orchestrate Chainlink's decentralized services (DONs, OCR, data feeds, VRF, CCIP, Functions).

### CRE Architecture
```
┌─────────────────────────────────────┐
│           Workflow Engine           │
│  (Rust-based DAG execution engine)  │
├─────────────┬───────────────────────┤
│ Capabilities│    Capability API     │
│  Registry   │  (traits/interfaces)  │
├─────────────┴───────────────────────┤
│         DON Runtime Layer           │
│  (OCR3, consensus, P2P transport)   │
├─────────────────────────────────────┤
│     Node Operator Infrastructure    │
│  (Chainlink node, job distributor)  │
└─────────────────────────────────────┘
```

### Core Concepts

**Capabilities** — Modular, composable units of functionality that a DON can execute:
- **Trigger Capabilities**: Event sources (on-chain events, cron, webhook, price threshold)
- **Action Capabilities**: Side effects (send transaction, call external API, write to chain)
- **Consensus Capabilities**: Agreement protocols (OCR3 aggregation, threshold signatures)
- **Target Capabilities**: On-chain delivery (write to EVM, Solana, Cosmos chains)

**Workflows** — DAGs of capabilities:
```yaml
# workflow.yaml — CRE Workflow Definition
name: "price-feed-with-privacy"
owner: "0xYourAddress"
triggers:
  - id: "price_trigger"
    type: "on_chain_event"
    config:
      contractAddress: "0x..."
      eventSignature: "PriceRequested(bytes32,uint256)"

consensus:
  - id: "aggregate_prices"
    type: "ocr3_median"
    config:
      sources: ["binance", "coinbase", "kraken"]
      deviationThreshold: "0.5%"
      heartbeat: "60s"

targets:
  - id: "deliver_price"
    type: "write_evm"
    config:
      chainId: 1
      contract: "0xPriceFeedContract"
      method: "updatePrice(bytes32,int256,uint256)"
```

### Building Custom Capabilities in Rust

```rust
use chainlink_cre::{Capability, CapabilityType, ExecutionContext, CapabilityResult};
use async_trait::async_trait;
use serde::{Deserialize, Serialize};

#[derive(Debug, Serialize, Deserialize)]
pub struct MyCapabilityConfig {
    pub threshold: f64,
    pub sources: Vec<String>,
}

pub struct MyCustomCapability {
    config: MyCapabilityConfig,
}

#[async_trait]
impl Capability for MyCustomCapability {
    fn capability_type(&self) -> CapabilityType {
        CapabilityType::Action
    }

    fn id(&self) -> &str {
        "my-custom-capability@1.0.0"  // Semantic versioning required
    }

    async fn execute(&self, ctx: ExecutionContext) -> CapabilityResult {
        // Access input from previous capability in the workflow DAG
        let input = ctx.inputs.get("price_data")?;

        // Your custom logic
        let result = self.process(input).await?;

        // Return output for next capability in DAG
        Ok(result.into())
    }
}
```

### CRE Workflow SDK Patterns

```rust
use chainlink_workflow_sdk::{Workflow, TriggerBuilder, ActionBuilder, ConsensusBuilder};

fn build_workflow() -> Workflow {
    Workflow::builder("my-workflow")
        .trigger(
            TriggerBuilder::cron("*/5 * * * *")  // Every 5 minutes
                .name("periodic_check")
        )
        .action(
            ActionBuilder::http_fetch("https://api.example.com/data")
                .name("fetch_data")
                .header("Authorization", "${secrets.API_KEY}")
                .timeout_seconds(30)
        )
        .consensus(
            ConsensusBuilder::ocr3_median()
                .name("aggregate")
                .min_responses(3)
                .deviation_threshold(0.01)
        )
        .target(
            TargetBuilder::evm_write()
                .chain_id(1)
                .contract("0x...")
                .method("submit(bytes)")
        )
        .build()
}
```

## Privacy in Chainlink Rust

### DECO (Decentralized Oracle Confidentiality)
DECO allows proving facts about web data (TLS sessions) without revealing the data itself.

```rust
use chainlink_deco::{DecoProver, DecoVerifier, TlsSession};

// Prover side (Chainlink node)
async fn prove_bank_balance_above_threshold() {
    let session = TlsSession::record("https://bank.example.com/api/balance").await;

    // Generate ZK proof that balance > 10000 WITHOUT revealing exact balance
    let proof = DecoProver::new(session)
        .add_claim("balance", Predicate::GreaterThan(10000))
        .prove()
        .await
        .expect("Proof generation failed");

    // proof can be verified on-chain without revealing the actual balance
}
```

### Threshold Encryption for Private Data Feeds
```rust
use chainlink_privacy::{ThresholdEncryption, SecretShare};

// DON nodes collectively encrypt/decrypt without any single node seeing plaintext
async fn private_data_feed(don_nodes: &[NodeId]) {
    let (public_key, shares) = ThresholdEncryption::keygen(
        don_nodes.len(),    // total nodes
        don_nodes.len() * 2 / 3,  // threshold (2/3 majority)
    );

    // Distribute shares to DON nodes
    for (node, share) in don_nodes.iter().zip(shares) {
        node.store_share(share).await;
    }

    // Encrypt data with DON public key
    let ciphertext = public_key.encrypt(sensitive_price_data);

    // Only threshold number of nodes can collectively decrypt
}
```

### Private Computation Patterns
```rust
// Using Chainlink Functions with privacy
use chainlink_functions::{FunctionsRequest, SecretsLocation};

fn build_private_request() -> FunctionsRequest {
    FunctionsRequest::builder()
        .source(r#"
            // This code runs in a TEE (Trusted Execution Environment)
            const apiKey = secrets.API_KEY;  // Never exposed on-chain
            const response = await Functions.makeHttpRequest({
                url: `https://private-api.com/data`,
                headers: { "Authorization": `Bearer ${apiKey}` }
            });
            // Only the result goes on-chain, not the raw data
            return Functions.encodeUint256(response.data.value);
        "#)
        .secrets_location(SecretsLocation::DONHosted)  // Encrypted, threshold-managed
        .build()
}
```

### On-Chain Privacy Techniques
```rust
// Commitment schemes for private oracle responses
use sha3::{Keccak256, Digest};

pub struct CommitRevealOracle;

impl CommitRevealOracle {
    /// Phase 1: Oracle commits hash(value || salt) on-chain
    pub fn commit(value: &[u8], salt: &[u8; 32]) -> [u8; 32] {
        let mut hasher = Keccak256::new();
        hasher.update(value);
        hasher.update(salt);
        hasher.finalize().into()
    }

    /// Phase 2: After commit period, reveal value + salt
    /// Smart contract verifies hash(value || salt) == commitment
    pub fn reveal(value: &[u8], salt: &[u8; 32], commitment: &[u8; 32]) -> bool {
        Self::commit(value, salt) == *commitment
    }
}
```

## Chainlink CCIP (Cross-Chain Interoperability Protocol)

### Architecture
```
Source Chain                              Destination Chain
┌──────────┐    ┌────────────┐          ┌──────────┐
│  Sender  │───>│ CCIP Router│          │ Receiver │
│ Contract │    │ (OnRamp)   │          │ Contract │
└──────────┘    └─────┬──────┘          └────▲─────┘
                      │                      │
                ┌─────▼──────┐          ┌────┴─────┐
                │   DON      │────────> │CCIP Router│
                │(Committing,│          │(OffRamp)  │
                │ Executing, │          └──────────┘
                │ RMN)       │
                └────────────┘
```

### CCIP Message Types
1. **Arbitrary Messaging** — Send any encoded data cross-chain
2. **Token Transfers** — Transfer tokens with Lock&Mint or Burn&Mint
3. **Programmable Token Transfers** — Tokens + data in single message

### Rust CCIP Client (Off-Chain Integration)
```rust
use ethers::prelude::*;
use chainlink_ccip::{CcipClient, CcipMessage, Lane, FeeToken};

async fn send_cross_chain_message(
    source_provider: &Provider<Http>,
    dest_chain_selector: u64,
) -> Result<H256, Box<dyn std::error::Error>> {
    let ccip = CcipClient::new(source_provider, CCIP_ROUTER_ADDRESS);

    // Build cross-chain message
    let message = CcipMessage::builder()
        .receiver(dest_contract_address)
        .data(ethers::abi::encode(&[
            Token::String("Hello from source chain".into()),
            Token::Uint(U256::from(42)),
        ]))
        .token_amounts(vec![
            TokenAmount {
                token: LINK_TOKEN_ADDRESS,
                amount: U256::from(1_000_000_000_000_000_000u128), // 1 LINK
            }
        ])
        .extra_args(
            ExtraArgs::v1()
                .gas_limit(200_000)
                .strict(false)  // Allow out-of-order execution
        )
        .fee_token(FeeToken::LINK)  // Pay fees in LINK (or native with FeeToken::Native)
        .build();

    // Get fee estimate
    let fee = ccip.get_fee(dest_chain_selector, &message).await?;
    println!("CCIP fee: {} LINK", ethers::utils::format_ether(fee));

    // Send message
    let tx_hash = ccip.ccip_send(dest_chain_selector, message).await?;

    // Track message status
    let message_id = ccip.get_message_id(tx_hash).await?;
    println!("CCIP Message ID: {:?}", message_id);
    // Track at: https://ccip.chain.link/msg/{message_id}

    Ok(tx_hash)
}
```

### CCIP Receiver Pattern (Solidity + Rust Interaction)
```solidity
// On-chain receiver (Solidity) — your Rust tooling deploys & interacts with this
contract MyCCIPReceiver is CCIPReceiver {
    mapping(uint64 => mapping(bytes => bool)) public allowlistedSenders;

    function _ccipReceive(Client.Any2EVMMessage memory message) internal override {
        // Validate source chain and sender
        require(allowlistedSenders[message.sourceChainSelector][message.sender]);

        // Decode and process
        (string memory text, uint256 value) = abi.decode(message.data, (string, uint256));
        // ... handle cross-chain message
    }
}
```

### CCIP Token Pool (Custom Token Bridge)
```rust
// Rust script to deploy and configure CCIP token pools
use ethers::prelude::*;

async fn setup_ccip_token_pool(
    source_chain: &Provider<Http>,
    dest_chain: &Provider<Http>,
) {
    // Deploy BurnMintTokenPool on source chain
    let source_pool = BurnMintTokenPool::deploy(
        source_chain,
        (token_address, vec![], rmnProxy, router)
    ).await.unwrap();

    // Deploy LockReleaseTokenPool on destination chain
    let dest_pool = LockReleaseTokenPool::deploy(
        dest_chain,
        (token_address, vec![], rmnProxy, router, true)
    ).await.unwrap();

    // Configure cross-chain lane
    source_pool.apply_chain_updates(vec![
        ChainUpdate {
            remote_chain_selector: dest_chain_selector,
            remote_pool_address: dest_pool.address().into(),
            allowed: true,
            rate_limiter: RateLimiterConfig {
                is_enabled: true,
                capacity: U256::from(1_000_000e18 as u128),
                rate: U256::from(100e18 as u128), // 100 tokens/sec refill
            },
        }
    ]).await.unwrap();
}
```

### CCIP Best Practices
- **Always** set gas limits appropriately — underestimation causes message failure
- **Always** allowlist source chains and senders — open receivers are exploitable
- **Always** implement rate limiting on token pools
- **Handle** message failures with `s_failedMessages` mapping and manual retry
- **Monitor** via CCIP Explorer: `https://ccip.chain.link`
- **Test** on testnets first: Sepolia ↔ Mumbai, Sepolia ↔ Fuji
- **RMN (Risk Management Network)**: Independent monitoring that can pause lanes if anomalies detected

### CCIP Lane Configuration (Niche)
```rust
// Supported chain selectors (these are NOT chain IDs)
const ETHEREUM_MAINNET: u64 = 5009297550715157269;
const POLYGON_MAINNET: u64 = 4051577828743386545;
const AVALANCHE_MAINNET: u64 = 6433500567565415381;
const ARBITRUM_MAINNET: u64 = 4949039107694359620;
const OPTIMISM_MAINNET: u64 = 3734403246176062136;
const BSC_MAINNET: u64 = 11344663589394136015;
const BASE_MAINNET: u64 = 15971525489660198786;
const SOLANA_MAINNET: u64 = 124615329519749607; // CCIP on Solana
```

## Chainlink Data Feeds in Rust

```rust
use ethers::prelude::*;

abigen!(
    AggregatorV3Interface,
    r#"[
        function latestRoundData() external view returns (uint80, int256, uint256, uint256, uint80)
        function decimals() external view returns (uint8)
        function description() external view returns (string)
    ]"#
);

async fn get_price(provider: &Provider<Http>, feed_address: Address) -> f64 {
    let feed = AggregatorV3Interface::new(feed_address, provider.into());
    let (_, answer, _, updated_at, _) = feed.latest_round_data().await.unwrap();
    let decimals = feed.decimals().await.unwrap();

    // CRITICAL: Check staleness
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH).unwrap().as_secs();
    assert!(now - updated_at.as_u64() < 3600, "Stale price feed!");

    answer.as_i128() as f64 / 10f64.powi(decimals as i32)
}
```

## Chainlink VRF v2.5 in Rust

```rust
// Request verifiable randomness
async fn request_randomness(
    provider: &Provider<Http>,
    coordinator: Address,
    sub_id: U256,
) {
    let vrf = VRFCoordinatorV25::new(coordinator, provider.into());

    let tx = vrf.request_random_words(
        RequestConfig {
            key_hash: KEYHASH_200_GWEI,  // Gas lane
            sub_id,
            request_confirmations: 3,
            callback_gas_limit: 100_000,
            num_words: 1,
            extra_args: encode_extra_args(true), // nativePayment = true
        }
    ).await.unwrap();
}
```

## Security Patterns for Chainlink Rust Systems

- **Always** check oracle response freshness (staleness threshold)
- **Always** validate round completeness (`answeredInRound >= roundId`)
- **Always** check for zero/negative prices from feeds
- **Never** use a single oracle source — aggregate multiple feeds
- **Never** trust oracle data without sanity bounds (circuit breakers)
- **Use** Chainlink's RMN for cross-chain message validation
- **Implement** fallback oracles for critical price feeds

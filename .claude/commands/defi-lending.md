# Uncollateralized Lending, LTV Systems & KYC

You are an expert in DeFi lending protocol design, specifically uncollateralized/undercollateralized loans, credit scoring on-chain, and KYC integration. Apply this niche knowledge when building lending platforms.

## Uncollateralized Lending Architecture

### Why It's Hard (And How to Do It)
Traditional DeFi lending (Aave, Compound) requires 150%+ collateralization. Uncollateralized lending requires **trust mechanisms** to replace collateral:

```
┌──────────────────────────────────────────────────┐
│              Trust Layer Options                  │
├──────────────────────────────────────────────────┤
│ 1. On-chain credit scoring (tx history, DeFi)    │
│ 2. Off-chain identity (KYC + credit bureau)      │
│ 3. Social/reputation staking (vouch networks)    │
│ 4. Revenue-based (protocol revenue as guarantee) │
│ 5. Institutional (legal agreements + on-chain)   │
│ 6. Flash loans (same-block repayment)            │
└──────────────────────────────────────────────────┘
```

### Protocol Architecture
```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│   Lender    │────>│  Lending     │<────│   Borrower      │
│   (deposits │     │  Pool        │     │   (requests loan)│
│    + earns  │     │              │     │                  │
│    yield)   │     │  - Interest  │     │  Credit Score:   │
└─────────────┘     │    accrual   │     │  - On-chain rep  │
                    │  - Risk      │     │  - KYC verified  │
                    │    tranches  │     │  - Revenue proof │
                    │  - Default   │     └─────────────────┘
                    │    handling  │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │  Insurance / │
                    │  First-loss  │
                    │  Capital     │
                    └──────────────┘
```

### Smart Contract Architecture (Solidity patterns, deployed via Rust tooling)

```solidity
// Core lending pool with credit lines
contract UncollateralizedPool {
    struct CreditLine {
        uint256 maxBorrow;        // Maximum borrowable amount
        uint256 currentDebt;      // Outstanding principal
        uint256 interestRate;     // Annual rate in basis points
        uint256 lastAccrual;      // Last interest accrual timestamp
        uint256 termEnd;          // Loan maturity date
        CreditTier tier;          // Risk tier
        bool isActive;
    }

    enum CreditTier { PRIME, NEAR_PRIME, SUBPRIME }

    mapping(address => CreditLine) public creditLines;
    mapping(CreditTier => TierConfig) public tierConfigs;

    // Only KYC-verified addresses can get credit lines
    modifier onlyVerified(address borrower) {
        require(kycRegistry.isVerified(borrower), "KYC required");
        _;
    }

    function issueCreditLine(
        address borrower,
        uint256 maxBorrow,
        uint256 interestRateBps,
        uint256 termDays,
        CreditTier tier
    ) external onlyUnderwriter onlyVerified(borrower) {
        // Credit line issuance logic
    }

    function borrow(uint256 amount) external {
        CreditLine storage cl = creditLines[msg.sender];
        require(cl.isActive, "No active credit line");
        require(cl.currentDebt + amount <= cl.maxBorrow, "Exceeds credit limit");

        _accrueInterest(msg.sender);
        cl.currentDebt += amount;

        IERC20(lendingToken).transfer(msg.sender, amount);
        emit Borrowed(msg.sender, amount);
    }

    function repay(uint256 amount) external {
        _accrueInterest(msg.sender);
        CreditLine storage cl = creditLines[msg.sender];

        uint256 repayAmount = amount > cl.currentDebt ? cl.currentDebt : amount;
        cl.currentDebt -= repayAmount;

        IERC20(lendingToken).transferFrom(msg.sender, address(this), repayAmount);
        emit Repaid(msg.sender, repayAmount);
    }
}
```

### On-Chain Credit Scoring (Rust Implementation)
```rust
use ethers::prelude::*;

pub struct CreditScorer {
    provider: Provider<Http>,
}

#[derive(Debug)]
pub struct CreditScore {
    pub score: u32,           // 300-850 (like FICO)
    pub max_ltv: f64,         // Maximum LTV allowed
    pub suggested_rate: f64,  // Suggested interest rate
    pub factors: Vec<CreditFactor>,
}

#[derive(Debug)]
pub struct CreditFactor {
    pub name: String,
    pub impact: i32,  // positive or negative
    pub description: String,
}

impl CreditScorer {
    pub async fn score_address(&self, address: Address) -> CreditScore {
        let mut score: i32 = 500; // Base score
        let mut factors = Vec::new();

        // Factor 1: Account age
        let first_tx_block = self.get_first_transaction(address).await;
        let account_age_days = self.blocks_to_days(first_tx_block);
        if account_age_days > 365 {
            score += 50;
            factors.push(CreditFactor {
                name: "Account Age".into(),
                impact: 50,
                description: format!("Account active for {} days", account_age_days),
            });
        }

        // Factor 2: DeFi interaction history
        let defi_protocols = self.count_defi_interactions(address).await;
        score += (defi_protocols * 10).min(80) as i32;

        // Factor 3: Loan repayment history (from known lending protocols)
        let repayment_history = self.check_repayment_history(address).await;
        match repayment_history {
            RepaymentHistory::Perfect => { score += 100; }
            RepaymentHistory::Good => { score += 50; }
            RepaymentHistory::Missed => { score -= 100; }
            RepaymentHistory::Defaulted => { score -= 200; }
            RepaymentHistory::None => { /* no change */ }
        }

        // Factor 4: ENS or other identity
        if self.has_ens(address).await {
            score += 20;
        }

        // Factor 5: Token holdings stability
        let holding_stability = self.analyze_holding_patterns(address).await;
        score += holding_stability;

        // Factor 6: Governance participation
        let gov_votes = self.count_governance_votes(address).await;
        score += (gov_votes * 5).min(30) as i32;

        let final_score = score.clamp(300, 850) as u32;

        CreditScore {
            score: final_score,
            max_ltv: Self::score_to_ltv(final_score),
            suggested_rate: Self::score_to_rate(final_score),
            factors,
        }
    }

    fn score_to_ltv(score: u32) -> f64 {
        match score {
            750..=850 => 100.0,  // Fully uncollateralized
            650..=749 => 80.0,   // 20% collateral
            550..=649 => 50.0,   // 50% collateral
            450..=549 => 30.0,   // 70% collateral
            _ => 0.0,            // No credit line
        }
    }

    fn score_to_rate(score: u32) -> f64 {
        match score {
            750..=850 => 5.0,    // Prime rate
            650..=749 => 8.0,
            550..=649 => 12.0,
            450..=549 => 18.0,
            _ => 25.0,
        }
    }
}
```

### Risk Tranching (Niche Pattern)
```rust
/// Senior tranche: Lower yield, first claim on repayments (lower risk)
/// Junior tranche: Higher yield, absorbs losses first (higher risk)
pub struct TranchedPool {
    pub senior_deposits: u128,
    pub junior_deposits: u128,
    pub total_loans: u128,
    pub defaults: u128,
}

impl TranchedPool {
    /// Junior tranche absorbs losses up to its full value
    /// Senior tranche only loses if defaults exceed junior capital
    pub fn calculate_losses(&self) -> (f64, f64) {
        let junior_loss = (self.defaults as f64 / self.junior_deposits as f64).min(1.0);
        let senior_loss = if self.defaults > self.junior_deposits as u128 {
            (self.defaults - self.junior_deposits as u128) as f64 / self.senior_deposits as f64
        } else {
            0.0
        };
        (senior_loss, junior_loss)
    }

    /// Yield distribution: junior gets higher rate for taking first-loss position
    pub fn yield_split(&self, total_interest: u128) -> (u128, u128) {
        // 70% of interest to junior (30% of capital, takes first loss)
        // 30% of interest to senior (70% of capital, protected)
        let junior_yield = total_interest * 70 / 100;
        let senior_yield = total_interest * 30 / 100;
        (senior_yield, junior_yield)
    }
}
```

## KYC Integration

### Architecture
```
User                    Your App                 KYC Provider           Blockchain
 │                        │                          │                     │
 │── Submit ID docs ─────>│                          │                     │
 │                        │── Forward for verify ───>│                     │
 │                        │<── Verification result ──│                     │
 │                        │                          │                     │
 │                        │── Issue SBT/credential ──┼────────────────────>│
 │                        │   (Soulbound Token or    │                     │
 │                        │    verifiable credential) │                     │
 │<── KYC approved ───────│                          │                     │
```

### KYC Provider Integration
```rust
// Supported KYC providers and their APIs
pub enum KycProvider {
    Synaps,          // Crypto-native, supports on-chain attestation
    Sumsub,          // Enterprise-grade, 220+ countries
    Onfido,          // Document + biometric verification
    Persona,         // Customizable verification flows
    WorldId,         // Proof-of-personhood (privacy-preserving, ZK-based)
    PolygonId,       // Self-sovereign identity with ZK proofs
    Civic,           // On-chain identity verification
    Fractal,         // DeFi-focused KYC with on-chain credentials
}

// Example: Synaps integration
pub struct SynapsKyc {
    api_key: String,
    client: reqwest::Client,
}

impl SynapsKyc {
    pub async fn create_session(&self, user_id: &str) -> Result<KycSession> {
        let response = self.client
            .post("https://api.synaps.io/v4/session/init")
            .header("Api-Key", &self.api_key)
            .json(&serde_json::json!({
                "alias": user_id,
                "tier": "full_kyc"  // or "basic", "aml_only"
            }))
            .send()
            .await?;

        let session: KycSession = response.json().await?;
        Ok(session)  // Returns session_id + iframe URL for frontend
    }

    pub async fn check_status(&self, session_id: &str) -> Result<KycStatus> {
        let response = self.client
            .get(format!("https://api.synaps.io/v4/session/info/{}", session_id))
            .header("Api-Key", &self.api_key)
            .send()
            .await?;

        Ok(response.json().await?)
    }
}
```

### On-Chain KYC Credentials (Soulbound Tokens)
```solidity
// Non-transferable KYC token
contract KYCCredential is ERC721, Ownable {
    struct Credential {
        uint256 issuedAt;
        uint256 expiresAt;
        uint8 tier;           // 1=basic, 2=full, 3=accredited investor
        bytes32 countryCode;  // ISO 3166-1 alpha-2 hash
        bool isActive;
    }

    mapping(address => Credential) public credentials;

    // Soulbound: override transfer to prevent it
    function _update(address to, uint256 tokenId, address auth)
        internal override returns (address)
    {
        address from = _ownerOf(tokenId);
        require(from == address(0) || to == address(0), "Soulbound: non-transferable");
        return super._update(to, tokenId, auth);
    }

    function issueCredential(address user, uint8 tier, bytes32 country) external onlyOwner {
        credentials[user] = Credential({
            issuedAt: block.timestamp,
            expiresAt: block.timestamp + 365 days,
            tier: tier,
            countryCode: country,
            isActive: true
        });
        _mint(user, uint256(uint160(user)));
    }

    // Other contracts check KYC status
    function isVerified(address user) external view returns (bool) {
        Credential memory cred = credentials[user];
        return cred.isActive && block.timestamp < cred.expiresAt;
    }

    function isAccredited(address user) external view returns (bool) {
        return credentials[user].tier >= 3;
    }
}
```

### Privacy-Preserving KYC (Zero-Knowledge)
```rust
// Using ZK proofs to verify KYC without revealing personal data
// "I am KYC'd and over 18" without revealing name, DOB, address

use ark_circom::{CircomBuilder, CircomConfig};
use ark_groth16::Groth16;

pub struct ZkKyc;

impl ZkKyc {
    /// Generate a ZK proof that user meets criteria without revealing data
    pub async fn generate_proof(
        user_data: &EncryptedUserData,
        criteria: &VerificationCriteria,
    ) -> ZkProof {
        // Circuit proves:
        // 1. User has valid KYC from approved provider
        // 2. User meets age requirement
        // 3. User is not on sanctions list
        // 4. User is in allowed jurisdiction
        // WITHOUT revealing: name, DOB, address, document numbers

        let cfg = CircomConfig::new("kyc_verify.wasm", "kyc_verify.r1cs").unwrap();
        let mut builder = CircomBuilder::new(cfg);

        builder.push_input("kyc_provider_signature", user_data.provider_sig);
        builder.push_input("age_threshold", criteria.min_age);
        builder.push_input("allowed_jurisdictions_root", criteria.jurisdiction_merkle_root);

        let circuit = builder.build().unwrap();
        let proof = Groth16::prove(&proving_key, circuit, &mut rng).unwrap();

        proof
    }
}
```

### Compliance Patterns
- **Travel Rule**: For transfers > $3000, must share sender/receiver info
- **OFAC Screening**: Check addresses against Chainalysis/TRM sanctions oracles
- **Accredited Investor**: Required for certain DeFi products (Reg D exemption)
- **Geographic Restrictions**: Block sanctioned jurisdictions at contract level
- **Ongoing Monitoring**: Re-verify KYC annually, monitor for suspicious activity

### Default Handling
```rust
pub struct DefaultManager;

impl DefaultManager {
    /// Grace period before marking as default (typically 30-90 days)
    pub fn check_default_status(
        payment_due: u64,     // timestamp
        current_time: u64,
        grace_period: u64,    // seconds
    ) -> LoanStatus {
        if current_time <= payment_due {
            LoanStatus::Current
        } else if current_time <= payment_due + grace_period {
            LoanStatus::Delinquent
        } else {
            LoanStatus::Default
        }
    }

    /// Recovery process for defaults
    pub async fn handle_default(borrower: Address, loan_id: u256) {
        // 1. Mark loan as defaulted on-chain
        // 2. Report to on-chain credit registry (reduces future credit score)
        // 3. Trigger insurance/first-loss capital claim
        // 4. If legal entity: initiate off-chain collection
        // 5. Blacklist address from future borrowing
    }
}
```

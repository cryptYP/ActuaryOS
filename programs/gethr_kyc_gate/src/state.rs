use anchor_lang::prelude::*;

#[account]
#[derive(InitSpace)]
pub struct KycConfig {
    pub authority: Pubkey,
    pub chainlink_privacy_oracle: Pubkey,
    pub total_attestations: u64,
    pub bump: u8,
}

#[derive(AnchorSerialize, AnchorDeserialize, Clone, Copy, PartialEq, Eq, InitSpace)]
pub enum KycLevel {
    None,          // No KYC, no uncollateralized credit
    Basic,         // $500 uncollateralized limit
    Standard,      // $2,000 uncollateralized limit
    Enhanced,      // $10,000 uncollateralized limit
    Premium,       // $100,000 uncollateralized limit
}

#[derive(AnchorSerialize, AnchorDeserialize, Clone, Copy, PartialEq, Eq, InitSpace)]
pub enum CreditTier {
    NoCredit,
    Tier1,         // Basic - $500
    Tier2,         // Standard - $2,000
    Tier3,         // Enhanced - $10,000
    Tier4,         // Premium - $100,000
}

#[derive(AnchorSerialize, AnchorDeserialize, Clone, Copy, PartialEq, Eq, InitSpace)]
pub enum KycProvider {
    Synaps,
    Sumsub,
    WorldId,
    PolygonId,
}

#[account]
#[derive(InitSpace)]
pub struct KycAttestation {
    pub user: Pubkey,
    pub kyc_level: KycLevel,
    pub credit_tier: CreditTier,
    pub attestation_hash: [u8; 32],
    pub provider: KycProvider,
    pub uncollateralized_limit_usd: u64,   // 6 decimals
    pub created_at: i64,
    pub expires_at: i64,
    pub updated_at: i64,
    pub is_active: bool,
    pub bump: u8,
}

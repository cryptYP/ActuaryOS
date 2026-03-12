use anchor_lang::prelude::*;

pub mod errors;
pub mod instructions;
pub mod state;

use instructions::*;
use state::{KycLevel, KycProvider};

declare_id!("Kyc1111111111111111111111111111111111111111");

#[program]
pub mod gethr_kyc_gate {
    use super::*;

    pub fn initialize(ctx: Context<Initialize>) -> Result<()> {
        instructions::initialize::handler(ctx)
    }

    pub fn verify_kyc(
        ctx: Context<VerifyKyc>,
        kyc_level: KycLevel,
        attestation_hash: [u8; 32],
        provider: KycProvider,
        validity_days: u16,
    ) -> Result<()> {
        instructions::verify_kyc::handler(ctx, kyc_level, attestation_hash, provider, validity_days)
    }

    pub fn revoke_kyc(ctx: Context<RevokeKyc>) -> Result<()> {
        instructions::revoke_kyc::handler(ctx)
    }
}

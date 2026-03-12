use anchor_lang::prelude::*;
use crate::errors::KycError;
use crate::state::{CreditTier, KycAttestation, KycConfig, KycLevel};

#[derive(Accounts)]
pub struct RevokeKyc<'info> {
    pub authority: Signer<'info>,

    #[account(
        seeds = [b"kyc_config"],
        bump = config.bump,
        constraint = config.authority == authority.key() @ KycError::Unauthorized,
    )]
    pub config: Account<'info, KycConfig>,

    /// CHECK: The user whose KYC is being revoked
    pub user: UncheckedAccount<'info>,

    #[account(
        mut,
        seeds = [b"kyc_attestation", user.key().as_ref()],
        bump = attestation.bump,
        constraint = attestation.user == user.key() @ KycError::Unauthorized,
    )]
    pub attestation: Account<'info, KycAttestation>,
}

pub fn handler(ctx: Context<RevokeKyc>) -> Result<()> {
    let attestation = &mut ctx.accounts.attestation;

    require!(attestation.is_active, KycError::AlreadyRevoked);

    attestation.kyc_level = KycLevel::None;
    attestation.credit_tier = CreditTier::NoCredit;
    attestation.uncollateralized_limit_usd = 0;
    attestation.is_active = false;
    attestation.updated_at = Clock::get()?.unix_timestamp;

    Ok(())
}

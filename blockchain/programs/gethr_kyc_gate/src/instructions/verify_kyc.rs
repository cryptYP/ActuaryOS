use anchor_lang::prelude::*;
use crate::errors::KycError;
use crate::state::{CreditTier, KycAttestation, KycConfig, KycLevel, KycProvider};

#[derive(Accounts)]
pub struct VerifyKyc<'info> {
    #[account(mut)]
    pub authority: Signer<'info>,

    #[account(
        mut,
        seeds = [b"kyc_config"],
        bump = config.bump,
        constraint = config.authority == authority.key() @ KycError::Unauthorized,
    )]
    pub config: Account<'info, KycConfig>,

    /// CHECK: The user receiving the KYC attestation
    pub user: UncheckedAccount<'info>,

    #[account(
        init_if_needed,
        payer = authority,
        space = 8 + KycAttestation::INIT_SPACE,
        seeds = [b"kyc_attestation", user.key().as_ref()],
        bump,
    )]
    pub attestation: Account<'info, KycAttestation>,

    pub system_program: Program<'info, System>,
}

pub fn handler(
    ctx: Context<VerifyKyc>,
    kyc_level: KycLevel,
    attestation_hash: [u8; 32],
    provider: KycProvider,
    validity_days: u16,
) -> Result<()> {
    require!(validity_days > 0, KycError::InvalidValidityDays);

    let clock = Clock::get()?;
    let expires_at = clock
        .unix_timestamp
        .checked_add((validity_days as i64).checked_mul(86400).ok_or(KycError::Overflow)?)
        .ok_or(KycError::Overflow)?;

    let (credit_tier, limit_usd) = match kyc_level {
        KycLevel::None => (CreditTier::NoCredit, 0),
        KycLevel::Basic => (CreditTier::Tier1, 500_000_000),          // $500
        KycLevel::Standard => (CreditTier::Tier2, 2_000_000_000),     // $2,000
        KycLevel::Enhanced => (CreditTier::Tier3, 10_000_000_000),    // $10,000
        KycLevel::Premium => (CreditTier::Tier4, 100_000_000_000),    // $100,000
    };

    let attestation = &mut ctx.accounts.attestation;
    attestation.user = ctx.accounts.user.key();
    attestation.kyc_level = kyc_level;
    attestation.credit_tier = credit_tier;
    attestation.attestation_hash = attestation_hash;
    attestation.provider = provider;
    attestation.uncollateralized_limit_usd = limit_usd;
    attestation.created_at = clock.unix_timestamp;
    attestation.expires_at = expires_at;
    attestation.updated_at = clock.unix_timestamp;
    attestation.is_active = true;
    attestation.bump = ctx.bumps.attestation;

    let config = &mut ctx.accounts.config;
    config.total_attestations = config.total_attestations.checked_add(1).ok_or(error!(KycError::Overflow))?;

    Ok(())
}

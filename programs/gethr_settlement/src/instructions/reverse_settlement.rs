use anchor_lang::prelude::*;
use crate::errors::SettlementError;
use crate::state::{SettlementConfig, SettlementRecord, SettlementStatus};

#[derive(Accounts)]
pub struct ReverseSettlement<'info> {
    pub authority: Signer<'info>,

    #[account(
        seeds = [b"settlement_config"],
        bump = config.bump,
        constraint = config.authority == authority.key() @ SettlementError::Unauthorized,
    )]
    pub config: Account<'info, SettlementConfig>,

    #[account(
        mut,
        seeds = [b"settlement", record.auth_id.to_le_bytes().as_ref()],
        bump = record.bump,
    )]
    pub record: Account<'info, SettlementRecord>,
}

pub fn handler(ctx: Context<ReverseSettlement>) -> Result<()> {
    let record = &mut ctx.accounts.record;

    require!(
        record.status == SettlementStatus::Completed,
        SettlementError::AlreadyReversed
    );

    record.status = SettlementStatus::Reversed;
    record.updated_at = Clock::get()?.unix_timestamp;

    // Note: Actual USDC refund transfer would be handled off-chain or
    // via a separate refund instruction with merchant cooperation.
    // This marks the record for accounting purposes.

    Ok(())
}

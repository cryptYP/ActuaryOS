use anchor_lang::prelude::*;
use crate::errors::LendingError;
use crate::state::{CreditPosition, LendingConfig, PositionStatus};

#[derive(Accounts)]
pub struct ClosePosition<'info> {
    pub authority: Signer<'info>,

    #[account(
        seeds = [b"lending_config"],
        bump = config.bump,
        constraint = config.authority == authority.key() @ LendingError::Unauthorized,
    )]
    pub config: Account<'info, LendingConfig>,

    #[account(
        mut,
        seeds = [b"position", position.user.as_ref(), position.position_id.to_le_bytes().as_ref()],
        bump = position.bump,
    )]
    pub position: Account<'info, CreditPosition>,
}

pub fn handler(ctx: Context<ClosePosition>) -> Result<()> {
    let position = &mut ctx.accounts.position;

    require!(
        position.status == PositionStatus::Repaid,
        LendingError::InvalidStatus
    );
    require!(
        position.outstanding_amount == 0,
        LendingError::OutstandingNotZero
    );

    position.status = PositionStatus::Reversed; // Closed/finalized
    position.updated_at = Clock::get()?.unix_timestamp;

    Ok(())
}

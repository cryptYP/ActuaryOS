use anchor_lang::prelude::*;
use crate::errors::LendingError;
use crate::state::{CreditPosition, LendingConfig, PositionStatus};

#[derive(Accounts)]
pub struct DefaultPosition<'info> {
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

pub fn handler(ctx: Context<DefaultPosition>) -> Result<()> {
    let position = &mut ctx.accounts.position;
    let clock = Clock::get()?;

    require!(
        position.status == PositionStatus::Active
            || position.status == PositionStatus::PartiallyRepaid,
        LendingError::InvalidStatus
    );
    require!(
        clock.unix_timestamp > position.due_at,
        LendingError::NotPastDue
    );

    position.status = PositionStatus::Defaulted;
    position.updated_at = clock.unix_timestamp;

    Ok(())
}

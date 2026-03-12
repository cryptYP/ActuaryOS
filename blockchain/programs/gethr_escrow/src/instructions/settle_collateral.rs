use anchor_lang::prelude::*;
use crate::errors::EscrowError;
use crate::state::{CollateralReservation, EscrowConfig, ReservationStatus};

#[derive(Accounts)]
pub struct SettleCollateral<'info> {
    pub authority: Signer<'info>,

    #[account(
        seeds = [b"escrow_config"],
        bump = config.bump,
        constraint = config.authority == authority.key() @ EscrowError::Unauthorized,
    )]
    pub config: Account<'info, EscrowConfig>,

    #[account(
        mut,
        seeds = [b"reservation", reservation.user.as_ref(), reservation.auth_id.to_le_bytes().as_ref()],
        bump = reservation.bump,
    )]
    pub reservation: Account<'info, CollateralReservation>,
}

pub fn handler(ctx: Context<SettleCollateral>, credit_position_id: u64) -> Result<()> {
    let reservation = &mut ctx.accounts.reservation;

    require!(
        reservation.status == ReservationStatus::Active,
        EscrowError::InvalidStatus
    );

    reservation.status = ReservationStatus::Settled;
    reservation.credit_position_id = credit_position_id;
    reservation.updated_at = Clock::get()?.unix_timestamp;

    Ok(())
}

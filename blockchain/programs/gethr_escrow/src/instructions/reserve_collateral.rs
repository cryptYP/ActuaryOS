use anchor_lang::prelude::*;
use anchor_spl::token::{self, Mint, Token, TokenAccount, Transfer};
use crate::errors::EscrowError;
use crate::state::{CollateralReservation, EscrowConfig, ReservationStatus};

#[derive(Accounts)]
#[instruction(auth_id: u64)]
pub struct ReserveCollateral<'info> {
    #[account(mut)]
    pub user: Signer<'info>,

    #[account(
        mut,
        seeds = [b"escrow_config"],
        bump = config.bump,
    )]
    pub config: Account<'info, EscrowConfig>,

    pub asset_mint: Account<'info, Mint>,

    #[account(
        init,
        payer = user,
        space = 8 + CollateralReservation::INIT_SPACE,
        seeds = [b"reservation", user.key().as_ref(), auth_id.to_le_bytes().as_ref()],
        bump,
    )]
    pub reservation: Account<'info, CollateralReservation>,

    #[account(
        mut,
        constraint = user_token_account.owner == user.key(),
        constraint = user_token_account.mint == asset_mint.key(),
    )]
    pub user_token_account: Account<'info, TokenAccount>,

    #[account(
        init_if_needed,
        payer = user,
        seeds = [b"vault", asset_mint.key().as_ref()],
        bump,
        token::mint = asset_mint,
        token::authority = vault_authority,
    )]
    pub vault: Account<'info, TokenAccount>,

    /// CHECK: PDA authority for the vault
    #[account(
        seeds = [b"vault_authority"],
        bump,
    )]
    pub vault_authority: UncheckedAccount<'info>,

    pub token_program: Program<'info, Token>,
    pub system_program: Program<'info, System>,
    pub rent: Sysvar<'info, Rent>,
}

pub fn handler(
    ctx: Context<ReserveCollateral>,
    auth_id: u64,
    quantity: u64,
    ltv_bps: u16,
    value_usd: u64,
) -> Result<()> {
    require!(quantity > 0, EscrowError::ZeroAmount);
    require!(ltv_bps <= ctx.accounts.config.max_ltv_bps, EscrowError::LtvExceedsMax);
    require!(
        ctx.accounts.user_token_account.amount >= quantity,
        EscrowError::InsufficientBalance
    );

    // Transfer tokens to vault
    let cpi_accounts = Transfer {
        from: ctx.accounts.user_token_account.to_account_info(),
        to: ctx.accounts.vault.to_account_info(),
        authority: ctx.accounts.user.to_account_info(),
    };
    let cpi_ctx = CpiContext::new(ctx.accounts.token_program.to_account_info(), cpi_accounts);
    token::transfer(cpi_ctx, quantity)?;

    // Create reservation
    let reservation = &mut ctx.accounts.reservation;
    reservation.user = ctx.accounts.user.key();
    reservation.auth_id = auth_id;
    reservation.asset_mint = ctx.accounts.asset_mint.key();
    reservation.quantity = quantity;
    reservation.value_usd = value_usd;
    reservation.ltv_bps = ltv_bps;
    reservation.status = ReservationStatus::Active;
    reservation.credit_position_id = 0;
    reservation.created_at = Clock::get()?.unix_timestamp;
    reservation.updated_at = Clock::get()?.unix_timestamp;
    reservation.bump = ctx.bumps.reservation;
    reservation.vault_bump = ctx.bumps.vault;

    // Increment global counter
    let config = &mut ctx.accounts.config;
    config.total_reservations = config.total_reservations.checked_add(1).ok_or(error!(EscrowError::Overflow))?;

    Ok(())
}

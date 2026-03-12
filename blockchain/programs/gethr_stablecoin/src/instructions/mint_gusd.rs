use anchor_lang::prelude::*;
use anchor_spl::token::{self, Mint, MintTo, Token, TokenAccount};

use crate::errors::StablecoinError;
use crate::state::{MintRecord, MintStatus, StablecoinConfig};

// ============================================================================
// MintGusd — mints gUSD 1:1 against a gethr_lending position.
//
// Only the config authority can call this (typically the gethr backend after
// verifying the lending position is valid and sufficiently collateralised).
//
// Flow:
//   1. Authority calls mint_gusd(amount) with the user's position PDA
//   2. Program creates a MintRecord linking position → gUSD amount
//   3. gUSD tokens are minted to the user's associated token account
//   4. Config.total_minted is incremented
// ============================================================================

#[derive(Accounts)]
#[instruction(amount: u64)]
pub struct MintGusd<'info> {
    /// Config authority — only they can trigger mints.
    #[account(mut)]
    pub authority: Signer<'info>,

    /// Singleton config — checked for pause state and authority match.
    #[account(
        mut,
        seeds = [b"stablecoin_config"],
        bump = config.bump,
        has_one = authority @ StablecoinError::Unauthorized,
    )]
    pub config: Account<'info, StablecoinConfig>,

    /// The gUSD SPL Token mint — authority is the config PDA.
    #[account(
        mut,
        seeds = [b"gusd_mint"],
        bump,
    )]
    pub gusd_mint: Account<'info, Mint>,

    /// Per-position mint record PDA.
    #[account(
        init,
        payer = authority,
        space = 8 + MintRecord::INIT_SPACE,
        seeds = [b"mint_record", position.key().as_ref()],
        bump,
    )]
    pub mint_record: Account<'info, MintRecord>,

    /// The lending position this gUSD is backed by.
    /// CHECK: We store the key; the backend validates it off-chain against
    /// the gethr_lending program before calling mint.
    pub position: UncheckedAccount<'info>,

    /// The borrower who will receive gUSD.
    /// CHECK: stored in the mint record for tracking.
    pub user: UncheckedAccount<'info>,

    /// User's gUSD associated token account — tokens are minted here.
    #[account(
        mut,
        token::mint = gusd_mint,
        token::authority = user,
    )]
    pub user_gusd_ata: Account<'info, TokenAccount>,

    pub token_program: Program<'info, Token>,
    pub system_program: Program<'info, System>,
}

pub fn handler(ctx: Context<MintGusd>, amount: u64) -> Result<()> {
    let config = &mut ctx.accounts.config;

    // ── Guards ───────────────────────────────────────────────────────────
    require!(!config.paused, StablecoinError::Paused);
    require!(amount > 0, StablecoinError::ZeroMintAmount);
    require!(
        amount <= config.max_mint_per_position,
        StablecoinError::ExceedsMaxMint
    );

    // ── Mint gUSD tokens to user ────────────────────────────────────────
    let seeds: &[&[u8]] = &[b"stablecoin_config", &[config.bump]];
    let signer_seeds = &[seeds];

    token::mint_to(
        CpiContext::new_with_signer(
            ctx.accounts.token_program.to_account_info(),
            MintTo {
                mint: ctx.accounts.gusd_mint.to_account_info(),
                to: ctx.accounts.user_gusd_ata.to_account_info(),
                authority: ctx.accounts.config.to_account_info(),
            },
            signer_seeds,
        ),
        amount,
    )?;

    // ── Create MintRecord ───────────────────────────────────────────────
    let record = &mut ctx.accounts.mint_record;
    record.position = ctx.accounts.position.key();
    record.user = ctx.accounts.user.key();
    record.amount_minted = amount;
    record.interest_accrued = 0;
    record.last_accrual_ts = Clock::get()?.unix_timestamp;
    record.status = MintStatus::Active;
    record.bump = ctx.bumps.mint_record;

    // ── Update global counters ──────────────────────────────────────────
    config.total_minted = config
        .total_minted
        .checked_add(amount)
        .ok_or(StablecoinError::MathOverflow)?;

    msg!("Minted {} gUSD for position {}", amount, record.position);

    Ok(())
}

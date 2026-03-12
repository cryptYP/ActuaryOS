use anchor_lang::prelude::*;
use anchor_spl::token::{self, Burn, Mint, Token, TokenAccount};

use crate::errors::StablecoinError;
use crate::state::{MintRecord, MintStatus, StablecoinConfig};

// ============================================================================
// BurnGusd — burns gUSD on repayment, releasing the user's collateral.
//
// The `amount` burned must cover at least the outstanding principal.  Interest
// should be accrued (via `accrue_interest`) before calling burn so the record
// is up-to-date.
//
// After burn:
//   - MintRecord.amount_minted is decremented
//   - If fully repaid, MintRecord.status → Repaid
//   - Config.total_burned is incremented
// ============================================================================

#[derive(Accounts)]
#[instruction(amount: u64)]
pub struct BurnGusd<'info> {
    /// Config authority triggers the burn (backend orchestration).
    #[account(mut)]
    pub authority: Signer<'info>,

    /// Singleton config.
    #[account(
        mut,
        seeds = [b"stablecoin_config"],
        bump = config.bump,
        has_one = authority @ StablecoinError::Unauthorized,
    )]
    pub config: Account<'info, StablecoinConfig>,

    /// gUSD mint — tokens are burned from here.
    #[account(
        mut,
        seeds = [b"gusd_mint"],
        bump,
    )]
    pub gusd_mint: Account<'info, Mint>,

    /// The MintRecord for this position.
    #[account(
        mut,
        seeds = [b"mint_record", mint_record.position.as_ref()],
        bump = mint_record.bump,
    )]
    pub mint_record: Account<'info, MintRecord>,

    /// The user (borrower) who is repaying.
    pub user: Signer<'info>,

    /// User's gUSD token account — tokens are burned from here.
    #[account(
        mut,
        token::mint = gusd_mint,
        token::authority = user,
    )]
    pub user_gusd_ata: Account<'info, TokenAccount>,

    pub token_program: Program<'info, Token>,
}

pub fn handler(ctx: Context<BurnGusd>, amount: u64) -> Result<()> {
    let config = &mut ctx.accounts.config;
    let record = &mut ctx.accounts.mint_record;

    // ── Guards ───────────────────────────────────────────────────────────
    require!(!config.paused, StablecoinError::Paused);
    require!(amount > 0, StablecoinError::ZeroBurnAmount);
    require!(
        record.status == MintStatus::Active,
        StablecoinError::PositionNotActive
    );
    require!(
        amount <= record.amount_minted,
        StablecoinError::BurnExceedsMinted
    );

    // ── Burn gUSD from user's ATA ───────────────────────────────────────
    token::burn(
        CpiContext::new(
            ctx.accounts.token_program.to_account_info(),
            Burn {
                mint: ctx.accounts.gusd_mint.to_account_info(),
                from: ctx.accounts.user_gusd_ata.to_account_info(),
                authority: ctx.accounts.user.to_account_info(),
            },
        ),
        amount,
    )?;

    // ── Update MintRecord ───────────────────────────────────────────────
    record.amount_minted = record
        .amount_minted
        .checked_sub(amount)
        .ok_or(StablecoinError::MathOverflow)?;

    // If fully repaid (principal reduced to zero), mark as Repaid.
    if record.amount_minted == 0 {
        record.status = MintStatus::Repaid;
    }

    // ── Update global counters ──────────────────────────────────────────
    config.total_burned = config
        .total_burned
        .checked_add(amount)
        .ok_or(StablecoinError::MathOverflow)?;

    msg!(
        "Burned {} gUSD for position {} — remaining: {}",
        amount,
        record.position,
        record.amount_minted,
    );

    Ok(())
}

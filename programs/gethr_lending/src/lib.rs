use anchor_lang::prelude::*;

pub mod errors;
pub mod instructions;
pub mod state;

use instructions::*;
use state::RepaymentSource;

declare_id!("Lnd1111111111111111111111111111111111111111");

#[program]
pub mod gethr_lending {
    use super::*;

    pub fn initialize(
        ctx: Context<Initialize>,
        default_due_days: u16,
        interest_rate_bps: u16,
        max_position_usd: u64,
    ) -> Result<()> {
        instructions::initialize::handler(ctx, default_due_days, interest_rate_bps, max_position_usd)
    }

    pub fn create_position(
        ctx: Context<CreatePosition>,
        position_id: u64,
        auth_id: u64,
        amount: u64,
        collateral_value: u64,
        ltv_bps: u16,
    ) -> Result<()> {
        instructions::create_position::handler(ctx, position_id, auth_id, amount, collateral_value, ltv_bps)
    }

    pub fn repay(
        ctx: Context<Repay>,
        repayment_id: u64,
        amount: u64,
        source: RepaymentSource,
    ) -> Result<()> {
        instructions::repay::handler(ctx, repayment_id, amount, source)
    }

    pub fn close_position(ctx: Context<ClosePosition>) -> Result<()> {
        instructions::close_position::handler(ctx)
    }

    pub fn default_position(ctx: Context<DefaultPosition>) -> Result<()> {
        instructions::default_position::handler(ctx)
    }
}

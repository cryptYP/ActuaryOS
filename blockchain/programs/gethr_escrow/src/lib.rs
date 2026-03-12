use anchor_lang::prelude::*;

pub mod errors;
pub mod instructions;
pub mod state;

use instructions::*;

declare_id!("Esc1111111111111111111111111111111111111111");

#[program]
pub mod gethr_escrow {
    use super::*;

    pub fn initialize(
        ctx: Context<Initialize>,
        margin_call_ltv_bps: u16,
        liquidation_ltv_bps: u16,
        max_ltv_bps: u16,
    ) -> Result<()> {
        instructions::initialize::handler(ctx, margin_call_ltv_bps, liquidation_ltv_bps, max_ltv_bps)
    }

    pub fn reserve_collateral(
        ctx: Context<ReserveCollateral>,
        auth_id: u64,
        quantity: u64,
        ltv_bps: u16,
        value_usd: u64,
    ) -> Result<()> {
        instructions::reserve_collateral::handler(ctx, auth_id, quantity, ltv_bps, value_usd)
    }

    pub fn release_collateral(ctx: Context<ReleaseCollateral>) -> Result<()> {
        instructions::release_collateral::handler(ctx)
    }

    pub fn settle_collateral(
        ctx: Context<SettleCollateral>,
        credit_position_id: u64,
    ) -> Result<()> {
        instructions::settle_collateral::handler(ctx, credit_position_id)
    }

    pub fn liquidate_collateral(
        ctx: Context<LiquidateCollateral>,
        current_value_usd: u64,
    ) -> Result<()> {
        instructions::liquidate_collateral::handler(ctx, current_value_usd)
    }
}

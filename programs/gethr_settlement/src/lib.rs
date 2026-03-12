use anchor_lang::prelude::*;

pub mod errors;
pub mod instructions;
pub mod state;

use instructions::*;

declare_id!("Set1111111111111111111111111111111111111111");

#[program]
pub mod gethr_settlement {
    use super::*;

    pub fn initialize(ctx: Context<Initialize>, fee_bps: u16) -> Result<()> {
        instructions::initialize::handler(ctx, fee_bps)
    }

    pub fn settle_payment(
        ctx: Context<SettlePayment>,
        auth_id: u64,
        total_usd: u64,
        cash_portion: u64,
        crypto_portion: u64,
    ) -> Result<()> {
        instructions::settle_payment::handler(ctx, auth_id, total_usd, cash_portion, crypto_portion)
    }

    pub fn reverse_settlement(ctx: Context<ReverseSettlement>) -> Result<()> {
        instructions::reverse_settlement::handler(ctx)
    }
}

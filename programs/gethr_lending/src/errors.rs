use anchor_lang::prelude::*;

#[error_code]
pub enum LendingError {
    #[msg("Unauthorized: signer is not the authority")]
    Unauthorized,
    #[msg("Position amount exceeds maximum allowed")]
    ExceedsMaxPosition,
    #[msg("Invalid status for this operation")]
    InvalidStatus,
    #[msg("Outstanding balance is not zero")]
    OutstandingNotZero,
    #[msg("Repayment amount exceeds outstanding balance")]
    RepaymentExceedsOutstanding,
    #[msg("Amount must be greater than zero")]
    ZeroAmount,
    #[msg("Position is not past due")]
    NotPastDue,
    #[msg("Arithmetic overflow")]
    Overflow,
    #[msg("LTV exceeds maximum allowed")]
    LtvExceedsMax,
    #[msg("Position already closed")]
    AlreadyClosed,
}

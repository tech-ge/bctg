use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

#[derive(Debug, Serialize, Deserialize)]
pub struct MintRequest {
    pub user_id: String,
    pub fiat_amount: Decimal,
    pub fiat_currency: String,
    pub oracle_rate: Decimal, // Fiat units per 1 TGD (e.g., 100.00 KES)
}

#[derive(Debug, Serialize, Deserialize)]
pub struct MintReceipt {
    pub user_id: String,
    pub fiat_amount: Decimal,
    pub tgd_minted: Decimal,
    pub applied_rate: Decimal,
}

pub struct TgdEngine;

impl TgdEngine {
    /// Mint TGD tokens based on real-time fiat deposit and exchange oracle rate
    pub fn calculate_mint(request: MintRequest) -> Result<MintReceipt, &'static str> {
        if request.fiat_amount <= Decimal::ZERO {
            return Err("Fiat amount must be greater than zero.");
        }
        if request.oracle_rate <= Decimal::ZERO {
            return Err("Invalid currency oracle exchange rate.");
        }

        // TGD = Fiat Amount / Oracle Rate
        let tgd_minted = request.fiat_amount / request.oracle_rate;

        Ok(MintReceipt {
            user_id: request.user_id,
            fiat_amount: request.fiat_amount,
            tgd_minted: tgd_minted.round_dp(4), // Precision up to 4 decimal places
            applied_rate: request.oracle_rate,
        })
    }
}

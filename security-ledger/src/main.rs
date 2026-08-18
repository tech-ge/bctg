mod tgd_mint;
mod escrow_contract;
mod biometric_vault;
mod rule_enforcement;

use tgd_mint::{MintRequest, TgdEngine};
use rust_decimal::Decimal;
use std::str::FromStr;

fn main() {
    println!("TechGeo Security Ledger v0.1.0");

    // Demo mint
    let req = MintRequest {
        user_id: "demo-user".into(),
        fiat_amount: Decimal::from_str("1000.00").unwrap(),
        fiat_currency: "KES".into(),
        oracle_rate: Decimal::from_str("100.00").unwrap(),
    };

    match TgdEngine::calculate_mint(req) {
        Ok(receipt) => println!("Minted: {} TGD", receipt.tgd_minted),
        Err(e) => println!("Mint error: {}", e),
    }
}

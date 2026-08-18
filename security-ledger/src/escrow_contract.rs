use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};
use chrono::{DateTime, Utc};

#[derive(Debug, Serialize, Deserialize, Clone, PartialEq)]
pub enum EscrowStatus {
    Locked,
    Released,
    Cancelled,
    Expired,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct EscrowContract {
    pub escrow_id: String,
    pub payer_user_id: String,
    pub payee_user_id: String,
    pub amount_tgd: Decimal,
    pub point_b_lat: f64,
    pub point_b_lng: f64,
    pub geofence_radius_m: u32,
    pub status: EscrowStatus,
    pub biometric_required: bool,
    pub created_at: DateTime<Utc>,
    pub released_at: Option<DateTime<Utc>>,
}

impl EscrowContract {
    /// Conditional settlement: release only when GPS inside geofence + (optional) biometric
    pub fn try_release(
        &mut self,
        current_lat: f64,
        current_lng: f64,
        biometric_ok: bool,
    ) -> Result<(), &'static str> {
        if self.status != EscrowStatus::Locked {
            return Err("Escrow is not in LOCKED state");
        }

        let distance = haversine_m(
            self.point_b_lat,
            self.point_b_lng,
            current_lat,
            current_lng,
        );

        if distance > self.geofence_radius_m as f64 {
            return Err("Outside geofence – payment not released");
        }

        if self.biometric_required && !biometric_ok {
            return Err("Biometric handshake required but not verified");
        }

        self.status = EscrowStatus::Released;
        self.released_at = Some(Utc::now());
        Ok(())
    }
}

fn haversine_m(lat1: f64, lon1: f64, lat2: f64, lon2: f64) -> f64 {
    const R: f64 = 6_371_000.0;
    let dlat = (lat2 - lat1).to_radians();
    let dlon = (lon2 - lon1).to_radians();
    let a = (dlat / 2.0).sin().powi(2)
        + lat1.to_radians().cos() * lat2.to_radians().cos() * (dlon / 2.0).sin().powi(2);
    2.0 * R * a.sqrt().asin()
}

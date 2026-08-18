use chrono::{DateTime, Utc, Duration};
use serde::{Deserialize, Serialize};

#[derive(Debug, Serialize, Deserialize)]
pub struct Suspension {
    pub user_id: String,
    pub reason: String,
    pub suspended_at: DateTime<Utc>,
    pub expires_at: DateTime<Utc>,
    pub lifted: bool,
}

pub struct RuleEngine;

impl RuleEngine {
    /// Enforce 2-day AI suspension for rule breaks (mock GPS, teleportation, policy).
    pub fn suspend_for_rule_break(user_id: &str, reason: &str) -> Suspension {
        let now = Utc::now();
        Suspension {
            user_id: user_id.to_string(),
            reason: reason.to_string(),
            suspended_at: now,
            expires_at: now + Duration::days(2),
            lifted: false,
        }
    }

    pub fn is_active(suspension: &Suspension) -> bool {
        !suspension.lifted && Utc::now() < suspension.expires_at
    }
}

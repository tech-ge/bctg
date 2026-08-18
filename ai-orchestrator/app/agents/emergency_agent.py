"""
Fraud & Emergency Engine
- Mock GPS detection
- Impossible speed / teleportation (> 800 km/h)
- Rule-break → 2-day AI suspension
"""

from pydantic import BaseModel
from datetime import datetime, timedelta
from typing import Dict, Any

class TelemetryCheck(BaseModel):
    user_id: str
    reported_lat: float
    reported_lng: float
    is_mock_location: bool
    calculated_speed_kmh: float

class FraudEngine:
    SUSPENSION_DAYS = 2
    TELEPORT_THRESHOLD_KMH = 800.0

    @staticmethod
    def evaluate_telemetry(check: TelemetryCheck) -> Dict[str, Any]:
        # Rule 1: Immediate mock GPS detection
        if check.is_mock_location:
            return {
                "fraud_detected": True,
                "reason": "MOCK_GPS_DETECTED",
                "action": "ENFORCE_2DAY_AI_SUSPENSION",
                "suspension_expiry": (datetime.utcnow() + timedelta(days=FraudEngine.SUSPENSION_DAYS)).isoformat(),
                "user_id": check.user_id
            }

        # Rule 2: Impossible speed jump (teleportation)
        if check.calculated_speed_kmh > FraudEngine.TELEPORT_THRESHOLD_KMH:
            return {
                "fraud_detected": True,
                "reason": "IMPOSSIBLE_SPEED_TELEPORTATION",
                "action": "ENFORCE_2DAY_AI_SUSPENSION",
                "suspension_expiry": (datetime.utcnow() + timedelta(days=FraudEngine.SUSPENSION_DAYS)).isoformat(),
                "user_id": check.user_id
            }

        return {
            "fraud_detected": False,
            "status": "CLEAN",
            "user_id": check.user_id
        }

    @staticmethod
    def enforce_rule_break(user_id: str, reason: str = "RULE_BREAK") -> Dict[str, Any]:
        """Generic rule-break handler (e.g. policy violation)."""
        return {
            "fraud_detected": True,
            "reason": reason,
            "action": "ENFORCE_2DAY_AI_SUSPENSION",
            "suspension_expiry": (datetime.utcnow() + timedelta(days=FraudEngine.SUSPENSION_DAYS)).isoformat(),
            "user_id": user_id
        }

"""
Shared database helpers for TechGeo AI Orchestrator.
Uses psycopg2 for Postgres and pymongo for Mongo.
"""

import os
from contextlib import contextmanager
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
import uuid

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:
    psycopg2 = None

from pymongo import MongoClient

POSTGRES_URI = os.getenv(
    "POSTGRES_URI",
    "postgresql://techgeo_admin:techgeo_secure_password_2026@localhost:5432/techgeo_db"
)
MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://techgeo_admin:techgeo_secure_password_2026@localhost:27017/"
)

def get_mongo():
    client = MongoClient(MONGO_URI)
    return client["techgeo_logs"]

@contextmanager
def get_pg_cursor():
    if psycopg2 is None:
        raise RuntimeError("psycopg2 not installed. Run: pip install psycopg2-binary")
    conn = psycopg2.connect(POSTGRES_URI)
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

# ---------- Identity & Users ----------

def create_user(national_id: str, full_name: str, device_uuid: str,
                nationality: str = "Kenyan", phone: str = None) -> Dict[str, Any]:
    with get_pg_cursor() as cur:
        cur.execute("""
            INSERT INTO users (national_id, full_name, nationality, device_uuid, phone_number)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING user_id, national_id, full_name, device_uuid, tgd_balance, ai_status
        """, (national_id, full_name, nationality, device_uuid, phone))
        row = cur.fetchone()
        return dict(row)

def get_user_by_device(device_uuid: str) -> Optional[Dict]:
    with get_pg_cursor() as cur:
        cur.execute("SELECT * FROM users WHERE device_uuid = %s", (device_uuid,))
        row = cur.fetchone()
        return dict(row) if row else None

def get_user(user_id: str) -> Optional[Dict]:
    with get_pg_cursor() as cur:
        cur.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
        row = cur.fetchone()
        return dict(row) if row else None

# ---------- Ledger & Mint ----------

def mint_tgd(user_id: str, fiat_amount: float, fiat_currency: str = "KES",
             gateway_ref: str = None) -> Dict[str, Any]:
    with get_pg_cursor() as cur:
        cur.execute("SELECT fiat_per_one_tgd FROM currency_rates WHERE fiat_currency_code = %s",
                    (fiat_currency,))
        rate_row = cur.fetchone()
        if not rate_row:
            raise ValueError(f"No oracle rate for {fiat_currency}")
        rate = float(rate_row["fiat_per_one_tgd"])
        tgd = round(fiat_amount / rate, 4)
        ref = gateway_ref or f"MPESA-{uuid.uuid4().hex[:12].upper()}"

        cur.execute("""
            INSERT INTO fiat_deposits (user_id, fiat_amount, fiat_currency, applied_rate, tgd_credited, gateway_reference)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING deposit_id
        """, (user_id, fiat_amount, fiat_currency, rate, tgd, ref))

        cur.execute("""
            UPDATE users SET tgd_balance = tgd_balance + %s, updated_at = NOW()
            WHERE user_id = %s RETURNING tgd_balance
        """, (tgd, user_id))
        bal = cur.fetchone()["tgd_balance"]

        cur.execute("""
            INSERT INTO ledger_transactions (sender_user_id, receiver_user_id, amount_tgd, transaction_type, reference)
            VALUES (NULL, %s, %s, 'MINT', %s)
        """, (user_id, tgd, ref))

        return {"tgd_credited": tgd, "new_balance": float(bal), "gateway_reference": ref, "rate": rate}

def transfer_tgd(sender_id: str, receiver_id: str, amount: float) -> bool:
    with get_pg_cursor() as cur:
        cur.execute("SELECT transfer_tgd(%s::uuid, %s::uuid, %s)", (sender_id, receiver_id, amount))
        return cur.fetchone()[0]

# ---------- Escrow (Phase 2) ----------

def create_escrow(payer_id: str, payee_id: str, amount: float,
                  point_b_lat: float, point_b_lng: float,
                  radius_m: int = 50, biometric: bool = True) -> Dict:
    with get_pg_cursor() as cur:
        # Lock funds from payer
        cur.execute("SELECT tgd_balance FROM users WHERE user_id = %s FOR UPDATE", (payer_id,))
        bal = cur.fetchone()
        if not bal or float(bal["tgd_balance"]) < amount:
            raise ValueError("Insufficient TGD for escrow")
        cur.execute("UPDATE users SET tgd_balance = tgd_balance - %s WHERE user_id = %s", (amount, payer_id))
        cur.execute("""
            INSERT INTO escrow_contracts
            (payer_user_id, payee_user_id, amount_tgd, point_b_lat, point_b_lng, geofence_radius_m, biometric_required, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'LOCKED')
            RETURNING escrow_id, status, amount_tgd
        """, (payer_id, payee_id, amount, point_b_lat, point_b_lng, radius_m, biometric))
        row = cur.fetchone()
        cur.execute("""
            INSERT INTO ledger_transactions (sender_user_id, receiver_user_id, amount_tgd, transaction_type, status, reference)
            VALUES (%s, %s, %s, 'ESCROW_LOCK', 'ESCROW', %s)
        """, (payer_id, payee_id, amount, str(row["escrow_id"])))
        return dict(row)

def release_escrow(escrow_id: str, current_lat: float, current_lng: float,
                   biometric_ok: bool = False) -> Dict:
    with get_pg_cursor() as cur:
        cur.execute("SELECT * FROM escrow_contracts WHERE escrow_id = %s FOR UPDATE", (escrow_id,))
        esc = cur.fetchone()
        if not esc:
            raise ValueError("Escrow not found")
        if esc["status"] != "LOCKED":
            raise ValueError(f"Escrow status is {esc['status']}")

        # Haversine
        from math import radians, cos, sin, asin, sqrt
        R = 6371000
        dlat = radians(current_lat - float(esc["point_b_lat"]))
        dlon = radians(current_lng - float(esc["point_b_lng"]))
        a = sin(dlat/2)**2 + cos(radians(float(esc["point_b_lat"]))) * cos(radians(current_lat)) * sin(dlon/2)**2
        dist = 2 * R * asin(sqrt(a))

        if dist > esc["geofence_radius_m"]:
            return {"released": False, "reason": "OUTSIDE_GEOFENCE", "distance_m": round(dist, 1)}

        if esc["biometric_required"] and not biometric_ok:
            return {"released": False, "reason": "BIOMETRIC_REQUIRED"}

        # Release
        cur.execute("""
            UPDATE escrow_contracts SET status = 'RELEASED', released_at = NOW()
            WHERE escrow_id = %s
        """, (escrow_id,))
        cur.execute("UPDATE users SET tgd_balance = tgd_balance + %s WHERE user_id = %s",
                    (esc["amount_tgd"], esc["payee_user_id"]))
        cur.execute("""
            INSERT INTO ledger_transactions (sender_user_id, receiver_user_id, amount_tgd, transaction_type, status, reference)
            VALUES (%s, %s, %s, 'INTERNAL_TRANSFER', 'COMPLETED', %s)
        """, (esc["payer_user_id"], esc["payee_user_id"], esc["amount_tgd"], str(escrow_id)))
        return {"released": True, "amount_tgd": float(esc["amount_tgd"]), "distance_m": round(dist, 1)}

# ---------- Organizations & Attendance (Phase 3) ----------

def create_organization(business_name: str, manager_name: str,
                        lat: float, lng: float, static_ip: str, radius_m: int = 50) -> Dict:
    with get_pg_cursor() as cur:
        cur.execute("""
            INSERT INTO organizations (business_name, manager_name, office_latitude, office_longitude, office_static_ip, geofence_radius_m)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING org_id, business_name, office_static_ip
        """, (business_name, manager_name, lat, lng, static_ip, radius_m))
        return dict(cur.fetchone())

def spawn_employee(org_id: str, full_name: str, role: str, device_uuid: str, user_id: str = None) -> Dict:
    with get_pg_cursor() as cur:
        cur.execute("""
            INSERT INTO employees (org_id, user_id, full_name, role, device_uuid)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING employee_id, full_name, role, device_uuid
        """, (org_id, user_id, full_name, role, device_uuid))
        return dict(cur.fetchone())

def auto_check_in(employee_id: str, client_ip: str, lat: float, lng: float) -> Dict:
    with get_pg_cursor() as cur:
        cur.execute("""
            SELECT e.*, o.office_latitude, o.office_longitude, o.office_static_ip, o.geofence_radius_m
            FROM employees e JOIN organizations o ON e.org_id = o.org_id
            WHERE e.employee_id = %s
        """, (employee_id,))
        emp = cur.fetchone()
        if not emp:
            raise ValueError("Employee not found")

        ip_match = client_ip.strip() == emp["office_static_ip"].strip()

        from math import radians, cos, sin, asin, sqrt
        R = 6371000
        dlat = radians(lat - float(emp["office_latitude"]))
        dlon = radians(lng - float(emp["office_longitude"]))
        a = sin(dlat/2)**2 + cos(radians(float(emp["office_latitude"]))) * cos(radians(lat)) * sin(dlon/2)**2
        dist = 2 * R * asin(sqrt(a))
        gps_match = dist <= emp["geofence_radius_m"]

        if ip_match and gps_match:
            status = "AUTOMATIC_GEO_MATCH"
        elif not ip_match:
            status = "FAILED_IP"
        else:
            status = "FAILED_GPS"

        cur.execute("""
            INSERT INTO attendance_logs (employee_id, verified_ip, latitude, longitude, verification_status)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING log_id, verification_status, clock_in_time
        """, (employee_id, client_ip, lat, lng, status))
        log = cur.fetchone()
        return {
            "status": status,
            "distance_m": round(dist, 1),
            "ip_match": ip_match,
            "gps_match": gps_match,
            "log_id": str(log["log_id"])
        }

# ---------- Fraud / Suspension (Phase 4) ----------

def apply_suspension(user_id: str, reason: str, days: int = 2) -> Dict:
    expires = datetime.utcnow() + timedelta(days=days)
    with get_pg_cursor() as cur:
        cur.execute("""
            UPDATE users SET ai_status = 'RESTRICTED_2DAYS', restriction_expires_at = %s
            WHERE user_id = %s
        """, (expires, user_id))
        cur.execute("""
            INSERT INTO ai_suspensions (user_id, reason, expires_at)
            VALUES (%s, %s, %s)
            RETURNING suspension_id, expires_at
        """, (user_id, reason, expires))
        row = cur.fetchone()
        return {"suspended": True, "reason": reason, "expires_at": row["expires_at"].isoformat()}

def is_user_restricted(user_id: str) -> bool:
    with get_pg_cursor() as cur:
        cur.execute("""
            SELECT ai_status, restriction_expires_at FROM users WHERE user_id = %s
        """, (user_id,))
        row = cur.fetchone()
        if not row:
            return False
        if row["ai_status"] == "ACTIVE":
            return False
        if row["restriction_expires_at"] and row["restriction_expires_at"] > datetime.utcnow():
            return True
        # Auto-lift
        cur.execute("UPDATE users SET ai_status = 'ACTIVE', restriction_expires_at = NULL WHERE user_id = %s", (user_id,))
        return False

# ---------- M-Pesa style on-ramp (Phase 2/4) ----------

def create_pending_deposit(user_id: str, fiat_amount: float, fiat_currency: str = "KES",
                           phone: str = None) -> Dict[str, Any]:
    """Create a pending deposit record awaiting webhook confirmation."""
    import uuid as _uuid
    checkout_id = f"ws_CO_{_uuid.uuid4().hex[:16].upper()}"
    with get_pg_cursor() as cur:
        cur.execute("""
            INSERT INTO fiat_deposits (user_id, fiat_amount, fiat_currency, applied_rate, tgd_credited, gateway_reference)
            VALUES (%s, %s, %s, 0, 0, %s)
            RETURNING deposit_id, gateway_reference
        """, (user_id, fiat_amount, fiat_currency, checkout_id))
        # Note: applied_rate/tgd_credited = 0 until webhook confirms
        row = cur.fetchone()
        return {
            "deposit_id": str(row["deposit_id"]),
            "checkout_request_id": row["gateway_reference"],
            "phone": phone,
            "amount": fiat_amount,
            "currency": fiat_currency,
            "status": "PENDING_STK"
        }

def confirm_mpesa_payment(checkout_request_id: str, result_code: int = 0,
                          mpesa_receipt: str = None) -> Dict[str, Any]:
    """
    Webhook handler: when M-Pesa confirms payment (ResultCode 0),
    apply the real oracle rate and mint TGD.
    """
    with get_pg_cursor() as cur:
        cur.execute("""
            SELECT * FROM fiat_deposits WHERE gateway_reference = %s FOR UPDATE
        """, (checkout_request_id,))
        dep = cur.fetchone()
        if not dep:
            raise ValueError("Unknown CheckoutRequestID")
        if float(dep["tgd_credited"]) > 0:
            return {"status": "ALREADY_PROCESSED", "tgd_credited": float(dep["tgd_credited"])}

        if result_code != 0:
            return {"status": "PAYMENT_FAILED", "result_code": result_code}

        cur.execute("SELECT fiat_per_one_tgd FROM currency_rates WHERE fiat_currency_code = %s",
                    (dep["fiat_currency"],))
        rate_row = cur.fetchone()
        if not rate_row:
            raise ValueError(f"No oracle rate for {dep['fiat_currency']}")
        rate = float(rate_row["fiat_per_one_tgd"])
        tgd = round(float(dep["fiat_amount"]) / rate, 4)

        cur.execute("""
            UPDATE fiat_deposits
            SET applied_rate = %s, tgd_credited = %s, gateway_reference = COALESCE(%s, gateway_reference)
            WHERE deposit_id = %s
        """, (rate, tgd, mpesa_receipt or checkout_request_id, dep["deposit_id"]))

        cur.execute("""
            UPDATE users SET tgd_balance = tgd_balance + %s, updated_at = NOW()
            WHERE user_id = %s RETURNING tgd_balance
        """, (tgd, dep["user_id"]))
        bal = cur.fetchone()["tgd_balance"]

        cur.execute("""
            INSERT INTO ledger_transactions (sender_user_id, receiver_user_id, amount_tgd, transaction_type, reference)
            VALUES (NULL, %s, %s, 'MINT', %s)
        """, (dep["user_id"], tgd, mpesa_receipt or checkout_request_id))

        return {
            "status": "MINTED",
            "tgd_credited": tgd,
            "new_balance": float(bal),
            "rate": rate,
            "mpesa_receipt": mpesa_receipt
        }

def get_balance(user_id: str) -> Dict[str, Any]:
    with get_pg_cursor() as cur:
        cur.execute("SELECT user_id, full_name, tgd_balance, ai_status, restriction_expires_at FROM users WHERE user_id = %s",
                    (user_id,))
        row = cur.fetchone()
        if not row:
            raise ValueError("User not found")
        return dict(row)

def list_escrows(user_id: str) -> List[Dict]:
    with get_pg_cursor() as cur:
        cur.execute("""
            SELECT escrow_id, payer_user_id, payee_user_id, amount_tgd, status,
                   point_b_lat, point_b_lng, geofence_radius_m, created_at, released_at
            FROM escrow_contracts
            WHERE payer_user_id = %s OR payee_user_id = %s
            ORDER BY created_at DESC LIMIT 50
        """, (user_id, user_id))
        return [dict(r) for r in cur.fetchall()]

def get_suspension_status(user_id: str) -> Dict[str, Any]:
    restricted = is_user_restricted(user_id)
    with get_pg_cursor() as cur:
        cur.execute("""
            SELECT reason, suspended_at, expires_at, lifted
            FROM ai_suspensions WHERE user_id = %s
            ORDER BY suspended_at DESC LIMIT 1
        """, (user_id,))
        row = cur.fetchone()
        return {
            "user_id": user_id,
            "restricted": restricted,
            "latest": dict(row) if row else None
        }

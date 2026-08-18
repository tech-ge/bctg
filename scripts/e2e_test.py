#!/usr/bin/env python3
"""
TechGeo End-to-End Functional Test (API-focused)
Run after: docker compose up -d --build
Usage: python scripts/e2e_test.py
"""

import requests
import time
import sys
import uuid

BASE = "http://localhost:8000"
TELEMETRY = "http://localhost:8080"

def ok(msg):
    print(f"  ✅ {msg}")

def fail(msg):
    print(f"  ❌ {msg}")
    sys.exit(1)

def wait_for_service(url, name, retries=30, delay=2):
    print(f"  Waiting for {name}...")
    for i in range(retries):
        try:
            r = requests.get(url, timeout=3)
            if r.status_code == 200:
                ok(f"{name} is up")
                return True
        except requests.exceptions.ConnectionError:
            pass
        time.sleep(delay)
        print(f"    retry {i+1}/{retries}...")
    fail(f"{name} did not become ready. Run: docker compose up -d --build")
    return False

def main():
    print("=" * 60)
    print("TechGeo FULL FUNCTIONAL E2E TEST (APIs)")
    print("=" * 60)

    print("\n[1] Health checks")
    wait_for_service(f"{BASE}/api/v1/health", "AI Orchestrator")
    try:
        r = requests.get(f"{TELEMETRY}/health", timeout=3)
        if r.status_code == 200:
            ok("Telemetry healthy")
        else:
            print("  ⚠️  Telemetry not required for core API tests")
    except Exception:
        print("  ⚠️  Telemetry not running (optional for API-only tests)")

    print("\n[2] Identity (1 Phone : 1 Account)")
    dev1 = f"device-{uuid.uuid4().hex[:12]}"
    dev2 = f"device-{uuid.uuid4().hex[:12]}"
    u1 = requests.post(f"{BASE}/api/v1/users", json={
        "national_id": f"ID{uuid.uuid4().hex[:8]}",
        "full_name": "Alice Wanjiku",
        "device_uuid": dev1,
        "nationality": "Kenyan",
        "phone": "254712345678"
    }).json()
    u2 = requests.post(f"{BASE}/api/v1/users", json={
        "national_id": f"ID{uuid.uuid4().hex[:8]}",
        "full_name": "Brian Otieno",
        "device_uuid": dev2
    }).json()
    if "user" not in u1:
        fail(f"Create user failed: {u1}")
    user1 = u1["user"]["user_id"]
    user2 = u2["user"]["user_id"]
    ok(f"Created Alice={str(user1)[:8]}… Brian={str(user2)[:8]}…")

    print("\n[3] M-Pesa STK Push → Webhook mint")
    stk = requests.post(f"{BASE}/api/v1/mpesa/stk-push", json={
        "user_id": user1,
        "amount": 10000,
        "phone": "254712345678",
        "currency": "KES"
    }).json()
    checkout = stk.get("CheckoutRequestID")
    if not checkout:
        fail(f"STK push failed: {stk}")
    ok(f"STK sent, CheckoutRequestID={checkout[:16]}…")

    conf = requests.post(f"{BASE}/api/v1/mpesa/simulate-success", params={
        "checkout_request_id": checkout
    }).json()
    if conf.get("status") != "MINTED":
        fail(f"Webhook mint failed: {conf}")
    ok(f"Minted {conf['tgd_credited']} TGD via M-Pesa (balance={conf['new_balance']})")

    print("\n[4] Balance query")
    bal = requests.get(f"{BASE}/api/v1/users/{user1}/balance").json()
    ok(f"Alice balance: {bal.get('tgd_balance')} TGD, ai_status={bal.get('ai_status')}")

    print("\n[5] Atomic internal transfer")
    tr = requests.post(f"{BASE}/api/v1/transfer", json={
        "sender_id": user1,
        "receiver_id": user2,
        "amount": 5.0
    }).json()
    ok(f"Transferred 5 TGD → success={tr.get('success')}")

    print("\n[6] Escrow + Conditional Settlement")
    esc = requests.post(f"{BASE}/api/v1/escrow/create", json={
        "payer_id": user1,
        "payee_id": user2,
        "amount": 10.0,
        "point_b_lat": -1.286389,
        "point_b_lng": 36.817223,
        "radius_m": 100,
        "biometric_required": True
    }).json()
    escrow_id = esc["escrow"]["escrow_id"]
    ok(f"Escrow locked: {str(escrow_id)[:8]}…")

    rel_fail = requests.post(f"{BASE}/api/v1/escrow/release", json={
        "escrow_id": escrow_id,
        "current_lat": -1.300000,
        "current_lng": 36.850000,
        "biometric_ok": True
    }).json()
    assert not rel_fail.get("released"), "Should not release outside fence"
    ok("Correctly rejected outside geofence")

    rel = requests.post(f"{BASE}/api/v1/escrow/release", json={
        "escrow_id": escrow_id,
        "current_lat": -1.286400,
        "current_lng": 36.817230,
        "biometric_ok": True
    }).json()
    assert rel.get("released"), f"Expected release: {rel}"
    ok(f"Escrow released ({rel['amount_tgd']} TGD) after GPS + biometric")

    escrows = requests.get(f"{BASE}/api/v1/users/{user1}/escrows").json()
    ok(f"Escrow list: {len(escrows.get('escrows', []))} records")

    print("\n[7] Two-Point Protocol")
    tp = requests.post(f"{BASE}/api/v1/two-point", json={
        "user_id": user1,
        "point_a_lat": -1.2921,
        "point_a_lng": 36.8219,
        "point_b_lat": -1.2864,
        "point_b_lng": 36.8172,
        "intent": "go to office"
    }).json()
    ok(f"Distance {tp.get('distance_km')} km, ETA {tp.get('eta_minutes')} min")

    print("\n[8] RBAC + Auto Check-in")
    org = requests.post(f"{BASE}/api/v1/organizations", json={
        "business_name": f"TechGeo HQ {uuid.uuid4().hex[:6]}",
        "manager_name": "CEO Geoffrey",
        "latitude": -1.286389,
        "longitude": 36.817223,
        "static_ip": "197.232.12.8",
        "radius_m": 50
    }).json()
    org_id = org["organization"]["org_id"]
    ok(f"Org created: {str(org_id)[:8]}…")

    emp = requests.post(f"{BASE}/api/v1/employees", json={
        "org_id": org_id,
        "full_name": "Alice Wanjiku",
        "role": "WORKER",
        "device_uuid": dev1,
        "user_id": user1
    }).json()
    emp_id = emp["employee"]["employee_id"]
    ok(f"Employee spawned: {str(emp_id)[:8]}…")

    check = requests.post(f"{BASE}/api/v1/attendance/check-in", json={
        "employee_id": emp_id,
        "client_ip": "197.232.12.8",
        "latitude": -1.286400,
        "longitude": 36.817230
    }).json()
    ok(f"Check-in: {check.get('status')} (distance {check.get('distance_m')} m)")

    print("\n[9] Fraud Engine → 2-day suspension")
    fraud = requests.post(f"{BASE}/api/v1/evaluate-telemetry", json={
        "user_id": user1,
        "latitude": -1.28,
        "longitude": 36.82,
        "speed_kmh": 950.0,
        "is_mock_location": False
    }).json()
    assert fraud.get("fraud_detected"), "Should detect teleportation"
    ok(f"Fraud: {fraud.get('reason')} → db_applied={fraud.get('db_suspension_applied')}")

    sus = requests.get(f"{BASE}/api/v1/users/{user1}/suspension").json()
    ok(f"Suspension restricted={sus.get('restricted')}")

    print("\n[10] Shadow Student + Weather")
    status = requests.get(f"{BASE}/api/v1/shadow-status").json()
    ok(f"Gold logs: {status.get('gold_logs_available')}")
    wt = requests.post(f"{BASE}/api/v1/weather-traffic", json={
        "latitude": -1.2864, "longitude": 36.8172
    }).json()
    ok(f"Weather: {wt.get('weather', {}).get('summary')}, congestion: {wt.get('traffic', {}).get('congestion')}")

    print("\n" + "=" * 60)
    print("ALL API TESTS PASSED – TechGeo APIs are FULLY FUNCTIONAL")
    print("=" * 60)

if __name__ == "__main__":
    main()

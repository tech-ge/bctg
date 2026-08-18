"""
TechGeo AI Orchestrator – FULLY FUNCTIONAL
Phases 1–5 implemented with real DB writes, escrow, attendance, fraud, voice, weather.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Dict, Any, List
import os

from app.ml.shadow_student import ShadowStudentPipeline
from app.agents.emergency_agent import FraudEngine, TelemetryCheck
from app.agents.voice_agent import VoiceCloneManager
from app.agents.weather_traffic import WeatherTrafficEngine
from app.agents.phone_call_agent import PhoneCallAgent
from app.agents.agent_to_agent import AgentToAgentBus
from app import db as database

app = FastAPI(
    title="TechGeo AI Orchestrator – Full Functional",
    version="2.1.0",
    description="Complete Phases 1–5: Identity, Ledger, Escrow, RBAC, Fraud, Shadow Student, Voice, Weather"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to your Vercel domain in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class CreateUserReq(BaseModel):
    national_id: str
    full_name: str
    device_uuid: str
    nationality: str = "Kenyan"
    phone: Optional[str] = None

class MintReq(BaseModel):
    user_id: str
    fiat_amount: float
    fiat_currency: str = "KES"
    gateway_reference: Optional[str] = None

class TransferReq(BaseModel):
    sender_id: str
    receiver_id: str
    amount: float

class EscrowCreateReq(BaseModel):
    payer_id: str
    payee_id: str
    amount: float
    point_b_lat: float
    point_b_lng: float
    radius_m: int = 50
    biometric_required: bool = True

class EscrowReleaseReq(BaseModel):
    escrow_id: str
    current_lat: float
    current_lng: float
    biometric_ok: bool = False

class OrgCreateReq(BaseModel):
    business_name: str
    manager_name: str
    latitude: float
    longitude: float
    static_ip: str
    radius_m: int = 50

class EmployeeSpawnReq(BaseModel):
    org_id: str
    full_name: str
    role: str = "WORKER"
    device_uuid: str
    user_id: Optional[str] = None

class CheckInReq(BaseModel):
    employee_id: str
    client_ip: str
    latitude: float
    longitude: float

class ActivityLog(BaseModel):
    user_id: str
    intent_description: str
    latitude: float
    longitude: float
    speed_kmh: Optional[float] = None
    context: Optional[Dict[str, Any]] = None

class TelemetryPayload(BaseModel):
    user_id: str
    latitude: float
    longitude: float
    speed_kmh: float
    is_mock_location: bool = False
    client_ip: Optional[str] = None
    device_uuid: Optional[str] = None

class EmergencyRequest(BaseModel):
    user_id: str
    event_type: str = Field(..., description="ACCIDENT | HEALTH | UNUSUAL | FATIGUE")
    latitude: float
    longitude: float
    notes: Optional[str] = None

class VoiceSpeakRequest(BaseModel):
    user_id: str
    text: str
    target: str = "self"

class WeatherQuery(BaseModel):
    latitude: float
    longitude: float
    hours_ahead: int = 6

class TwoPointReq(BaseModel):
    user_id: str
    point_a_lat: float
    point_a_lng: float
    point_b_lat: float
    point_b_lng: float
    intent: str = "travel"

@app.get("/")
def root():
    return {
        "status": "TechGeo AI Engine FULLY ONLINE",
        "version": "2.0.0",
        "phases": ["1-Foundation", "2-Escrow+TwoPoint", "3-RBAC+Attendance", "4-Security+Fraud", "5-ShadowStudent"],
        "directives": [
            "Identity & Trust (1 Phone : 1 Account)",
            "Financial Sovereignty (atomic TGD)",
            "Two-Point Protocol",
            "Conditional Settlement (GPS + Biometric)",
            "Hierarchical Governance (CEO→Worker)",
            "Recursive Evolution (Shadow Student)",
            "Mirror Security"
        ]
    }

@app.get("/api/v1/health")
def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}

@app.post("/api/v1/users")
def create_user(req: CreateUserReq):
    try:
        user = database.create_user(req.national_id, req.full_name, req.device_uuid, req.nationality, req.phone)
        return {"status": "CREATED", "user": user}
    except Exception as e:
        raise HTTPException(400, str(e))

@app.get("/api/v1/users/by-device/{device_uuid}")
def get_by_device(device_uuid: str):
    user = database.get_user_by_device(device_uuid)
    if not user:
        raise HTTPException(404, "User not found")
    return user

@app.post("/api/v1/mint")
def mint_tgd(req: MintReq):
    try:
        result = database.mint_tgd(req.user_id, req.fiat_amount, req.fiat_currency, req.gateway_reference)
        return {"status": "MINTED", **result}
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/v1/transfer")
def transfer(req: TransferReq):
    try:
        ok = database.transfer_tgd(req.sender_id, req.receiver_id, req.amount)
        return {"status": "TRANSFERRED", "success": ok}
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/v1/escrow/create")
def escrow_create(req: EscrowCreateReq):
    try:
        esc = database.create_escrow(
            req.payer_id, req.payee_id, req.amount,
            req.point_b_lat, req.point_b_lng, req.radius_m, req.biometric_required
        )
        return {"status": "ESCROW_LOCKED", "escrow": esc}
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/v1/escrow/release")
def escrow_release(req: EscrowReleaseReq):
    try:
        result = database.release_escrow(
            req.escrow_id, req.current_lat, req.current_lng, req.biometric_ok
        )
        return result
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/v1/two-point")
def two_point(req: TwoPointReq):
    from math import radians, cos, sin, asin, sqrt
    R = 6371000
    dlat = radians(req.point_b_lat - req.point_a_lat)
    dlon = radians(req.point_b_lng - req.point_a_lng)
    a = sin(dlat/2)**2 + cos(radians(req.point_a_lat)) * cos(radians(req.point_b_lat)) * sin(dlon/2)**2
    dist_m = 2 * R * asin(sqrt(a))
    dist_km = dist_m / 1000

    engine = WeatherTrafficEngine()
    traffic = engine.get_prediction(req.point_a_lat, req.point_a_lng)
    avg_speed = traffic["traffic"]["avg_speed_kmh"] or 30
    eta_min = (dist_km / max(avg_speed, 5)) * 60

    pipeline = ShadowStudentPipeline()
    pipeline.gold_collection.insert_one({
        "user_id": req.user_id,
        "intent": req.intent,
        "location": {"lat": req.point_a_lat, "lng": req.point_a_lng},
        "context": {"point_b": {"lat": req.point_b_lat, "lng": req.point_b_lng}, "dist_km": round(dist_km, 2)},
        "timestamp": datetime.utcnow().isoformat()
    })

    return {
        "feasible": dist_km < 200,
        "distance_km": round(dist_km, 2),
        "eta_minutes": round(eta_min, 1),
        "congestion": traffic["traffic"]["congestion"],
        "recommendation": "Proceed" if dist_km < 50 else "Consider alternative or wait for lower congestion"
    }

@app.post("/api/v1/organizations")
def create_org(req: OrgCreateReq):
    try:
        org = database.create_organization(
            req.business_name, req.manager_name,
            req.latitude, req.longitude, req.static_ip, req.radius_m
        )
        return {"status": "ORG_CREATED", "organization": org}
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/v1/employees")
def spawn_employee(req: EmployeeSpawnReq):
    try:
        emp = database.spawn_employee(req.org_id, req.full_name, req.role, req.device_uuid, req.user_id)
        return {"status": "EMPLOYEE_SPAWNED", "employee": emp}
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/v1/attendance/check-in")
def check_in(req: CheckInReq):
    try:
        result = database.auto_check_in(req.employee_id, req.client_ip, req.latitude, req.longitude)
        return result
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/v1/log-activity")
async def log_activity(log: ActivityLog):
    if database.is_user_restricted(log.user_id):
        raise HTTPException(403, "AI usage restricted (rule suspension active)")
    pipeline = ShadowStudentPipeline()
    entry = {
        "user_id": log.user_id,
        "intent": log.intent_description,
        "location": {"lat": log.latitude, "lng": log.longitude},
        "speed_kmh": log.speed_kmh,
        "context": log.context or {},
        "timestamp": datetime.utcnow().isoformat()
    }
    pipeline.gold_collection.insert_one(entry)
    return {"status": "SUCCESS", "log_id": "GOLD_LOG_RECORDED"}

@app.post("/api/v1/evaluate-telemetry")
async def evaluate_telemetry(payload: TelemetryPayload):
    check = TelemetryCheck(
        user_id=payload.user_id,
        reported_lat=payload.latitude,
        reported_lng=payload.longitude,
        is_mock_location=payload.is_mock_location,
        calculated_speed_kmh=payload.speed_kmh
    )
    result = FraudEngine.evaluate_telemetry(check)
    if result.get("fraud_detected"):
        try:
            database.apply_suspension(payload.user_id, result["reason"])
            result["db_suspension_applied"] = True
        except Exception as e:
            result["db_suspension_applied"] = False
            result["db_error"] = str(e)
    return result

@app.post("/api/v1/emergency")
async def trigger_emergency(req: EmergencyRequest):
    pipeline = ShadowStudentPipeline()
    event = {
        "user_id": req.user_id,
        "event_type": req.event_type,
        "location": {"lat": req.latitude, "lng": req.longitude},
        "notes": req.notes,
        "timestamp": datetime.utcnow().isoformat(),
        "action_taken": "EMERGENCY_PROTOCOL_INITIATED"
    }
    pipeline.db.emergency_events.insert_one(event)
    phone = PhoneCallAgent()
    call_result = phone.place_emergency_call(req.user_id)
    return {"status": "EMERGENCY_HANDLED", "event": event, "call": call_result}

@app.post("/api/v1/voice/speak")
async def voice_speak(req: VoiceSpeakRequest):
    if database.is_user_restricted(req.user_id):
        raise HTTPException(403, "AI usage restricted")
    manager = VoiceCloneManager()
    return manager.synthesize_and_route(req.user_id, req.text, req.target)

@app.post("/api/v1/weather-traffic")
async def weather_traffic(query: WeatherQuery):
    engine = WeatherTrafficEngine()
    return engine.get_prediction(query.latitude, query.longitude, query.hours_ahead)

@app.post("/api/v1/trigger-shadow-training")
async def trigger_shadow_training(background_tasks: BackgroundTasks):
    pipeline = ShadowStudentPipeline()
    background_tasks.add_task(pipeline.run_idle_lora_finetune)
    return {"status": "TRAINING_QUEUED", "message": "Shadow Student LoRA fine-tuning scheduled"}

@app.get("/api/v1/shadow-status")
def shadow_status():
    pipeline = ShadowStudentPipeline()
    count = pipeline.gold_collection.count_documents({})
    return {
        "gold_logs_available": count,
        "ready_for_training": count >= 10,
        "model_target": "techgeo-ai-v1-lora (native, no external APIs)"
    }


# ---------------------------------------------------------------------------
# Additional API gaps: M-Pesa webhook, balance, escrow list, suspension
# ---------------------------------------------------------------------------

class StkPushReq(BaseModel):
    user_id: str
    amount: float
    phone: str = Field(..., description="2547XXXXXXXX")
    currency: str = "KES"

class MpesaWebhookPayload(BaseModel):
    Body: Optional[Dict[str, Any]] = None
    # Simplified flat form also accepted
    CheckoutRequestID: Optional[str] = None
    ResultCode: Optional[int] = 0
    MpesaReceiptNumber: Optional[str] = None

@app.post("/api/v1/mpesa/stk-push")
def mpesa_stk_push(req: StkPushReq):
    """
    Simulate Safaricom STK Push initiation.
    Returns a CheckoutRequestID. Client should then wait for webhook
    or call the simulate-webhook endpoint for testing.
    """
    try:
        pending = database.create_pending_deposit(
            req.user_id, req.amount, req.currency, req.phone
        )
        return {
            "status": "STK_PUSH_SENT",
            "message": f"STK Push sent to {req.phone}. Enter M-Pesa PIN to complete.",
            "CheckoutRequestID": pending["checkout_request_id"],
            "deposit_id": pending["deposit_id"],
            "amount": req.amount,
            "currency": req.currency
        }
    except Exception as e:
        raise HTTPException(400, detail={"error": str(e), "code": "STK_INIT_FAILED"})

@app.post("/api/v1/mpesa/webhook")
def mpesa_webhook(payload: MpesaWebhookPayload):
    """
    M-Pesa callback (Safaricom style).
    On ResultCode 0 the pending deposit is confirmed and TGD is minted.
    """
    try:
        checkout_id = payload.CheckoutRequestID
        result_code = payload.ResultCode if payload.ResultCode is not None else 0
        receipt = payload.MpesaReceiptNumber

        # Also accept nested Safaricom Body.stkCallback shape
        if not checkout_id and payload.Body:
            cb = payload.Body.get("stkCallback", {})
            checkout_id = cb.get("CheckoutRequestID")
            result_code = cb.get("ResultCode", 1)
            meta = cb.get("CallbackMetadata", {}).get("Item", [])
            for item in meta:
                if item.get("Name") == "MpesaReceiptNumber":
                    receipt = item.get("Value")

        if not checkout_id:
            raise HTTPException(400, detail={"error": "Missing CheckoutRequestID", "code": "INVALID_WEBHOOK"})

        result = database.confirm_mpesa_payment(checkout_id, result_code, receipt)
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, detail={"error": str(e), "code": "WEBHOOK_FAILED"})

@app.post("/api/v1/mpesa/simulate-success")
def mpesa_simulate_success(checkout_request_id: str, receipt: str = None):
    """Test helper: pretend the user paid successfully."""
    try:
        result = database.confirm_mpesa_payment(
            checkout_request_id, result_code=0,
            mpesa_receipt=receipt or f"SIM{checkout_request_id[-8:]}"
        )
        return result
    except Exception as e:
        raise HTTPException(400, detail={"error": str(e), "code": "SIMULATE_FAILED"})

@app.get("/api/v1/users/{user_id}/balance")
def get_balance(user_id: str):
    try:
        return database.get_balance(user_id)
    except Exception as e:
        raise HTTPException(404, detail={"error": str(e), "code": "USER_NOT_FOUND"})

@app.get("/api/v1/users/{user_id}/escrows")
def list_user_escrows(user_id: str):
    try:
        return {"escrows": database.list_escrows(user_id)}
    except Exception as e:
        raise HTTPException(400, detail={"error": str(e)})

@app.get("/api/v1/users/{user_id}/suspension")
def suspension_status(user_id: str):
    try:
        return database.get_suspension_status(user_id)
    except Exception as e:
        raise HTTPException(400, detail={"error": str(e)})

# Consistent error handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    from fastapi.responses import JSONResponse
    if isinstance(exc, HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    return JSONResponse(
        status_code=500,
        content={"error": str(exc), "code": "INTERNAL_ERROR"}
    )

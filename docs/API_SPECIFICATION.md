# TechGeo API Specification v2.1 (API Gaps Closed)

Base URL: `http://localhost:8000`  
Swagger: `http://localhost:8000/docs`

## Identity & Ledger
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/users | Create user (national_id + device_uuid) |
| GET | /api/v1/users/by-device/{uuid} | Lookup by device fingerprint |
| GET | /api/v1/users/{id}/balance | TGD balance + AI status |
| GET | /api/v1/users/{id}/suspension | Suspension status |
| POST | /api/v1/mint | Direct mint (admin/test) |
| POST | /api/v1/transfer | Atomic internal TGD transfer |

## M-Pesa On-Ramp
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/mpesa/stk-push | Initiate STK Push (returns CheckoutRequestID) |
| POST | /api/v1/mpesa/webhook | Safaricom-style callback → mint TGD |
| POST | /api/v1/mpesa/simulate-success | Test helper: confirm payment |

## Escrow & Two-Point
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/escrow/create | Lock funds |
| POST | /api/v1/escrow/release | Release on GPS + biometric |
| GET | /api/v1/users/{id}/escrows | List user escrows |
| POST | /api/v1/two-point | Feasibility A→B + traffic ETA |

## RBAC & Attendance
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/organizations | Create org + geofence + static IP |
| POST | /api/v1/employees | Spawn role |
| POST | /api/v1/attendance/check-in | Dual-layer IP+GPS check-in |

## Fraud, Voice, AI
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/log-activity | Gold Log |
| POST | /api/v1/evaluate-telemetry | Fraud → DB suspension |
| POST | /api/v1/emergency | Emergency protocol |
| POST | /api/v1/voice/speak | Voice clone |
| POST | /api/v1/weather-traffic | Weather + congestion |
| POST | /api/v1/trigger-shadow-training | Queue LoRA |
| GET | /api/v1/shadow-status | Training readiness |

# TechGeo System Architecture Blueprint

**System Name:** TechGeo Ecosystem (TGD Network)  
**Target Region:** Kenya (Global Scalability)  
**Document Version:** 1.0.0  

See the root README.md and the original `TechGeo_System_Architecture_Blueprint.md` for the full narrative.

## Core Pillars

1. Global Financial Ledger (TGD)
2. Activity & Mobility Analytics (GPS + Phone)
3. Context-Aware Intelligence (AI Layer + Shadow Student)
4. Omni-Channel Business Monitor (CEO / Supervisor dashboards)

## Key Technical Choices

| Component              | Stack                          | Focus                              |
|------------------------|--------------------------------|------------------------------------|
| Financial Ledger       | Go / PostgreSQL / Rust         | ACID, sub-second atomic transfers  |
| GPS & Mobility         | Kotlin (edge) + Go + Kafka*    | Ultra-low battery, geo-partitioning|
| AI & Health / Voice    | Python, FastAPI, TFLite*       | On-device inference, isolation     |
| Business & Cloud       | Next.js, Node, Docker          | Multi-tenant, microservices        |

\* Future / optional.

## Data Stores

- **PostgreSQL**: users, organizations, employees, ledger, escrow, attendance, currency_rates, suspensions
- **MongoDB**: activity_gold_logs, traffic_route_logs, weather_cache, voice_models, emergency_events, venue_proximity

## Security Invariants

- 1 Device UUID ↔ 1 National ID
- Transactions only from primary phone + biometric
- Laptop Mirror is view-only
- Mock-GPS / teleportation → automatic 2-day AI suspension

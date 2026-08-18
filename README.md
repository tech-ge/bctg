# TechGeo Backend

**Stack:** FastAPI · Go · PostgreSQL · MongoDB · Rust (ledger) · Docker

## Services

| Service | Port | Role |
|---------|------|------|
| AI Orchestrator | 8000 | All business APIs (users, TGD, escrow, RBAC, fraud, M-Pesa, Shadow Student) |
| Telemetry | 8080 | GPS / speed / IP ingestion |
| Postgres | 5432 | Ledger, identity, orgs, attendance |
| MongoDB | 27017 | Gold logs, traffic, weather, voice |

## Local start

```bash
docker compose up -d --build
curl http://localhost:8000/api/v1/health
python scripts/e2e_test.py
```

Swagger: http://localhost:8000/docs

## Production deploy options

### Railway / Render / Fly.io
1. Connect this `backend/` folder as the root of a new service.
2. Use the included `docker-compose.yml` or deploy `ai-orchestrator` as a Docker service.
3. Provision managed Postgres + Mongo (or use the compose services).
4. Set env vars:

```
MONGO_URI=mongodb://...
POSTGRES_URI=postgresql://...
```

### Plain VPS
```bash
git clone <repo>
cd backend
docker compose up -d --build
# Point your domain to :8000 (nginx/caddy reverse proxy + TLS)
```

## Important API base path

All frontend calls go to:

```
https://<your-backend>/api/v1/...
```

See `docs/API_SPECIFICATION.md` for the full list.

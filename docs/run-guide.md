# Run Guide (`docs/run-guide.md`)

## Option A — Local Development (No Docker Required)

### 1. Backend API
```powershell
Copy-Item .env.example .env
# Edit .env to set generated local secrets (optional in development mode)
python -m uvicorn backend.api.main:app --reload --port 8000
```

### 2. Populate All 9 Acceptance Scenarios (Single Command)
```powershell
python scripts/run_acceptance.py
```
This resets/seeds synthetic baseline samples, runs all 9 acceptance scenarios, verifies every expected rating/priority/status assertion, and writes the alerts directly into the database so they appear immediately on the dashboard.

### 3. Officer Dashboard
```powershell
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173`.

**Demo accounts (development mode only — change/disable in production):**
| Username | Password | Role |
| --- | --- | --- |
| `officer_kol_01` | `AcciOfficer@2026!` | `officer` |
| `supervisor_hq` | `AcciSuper@2026!` | `supervisor` |
| `admin_sys` | `AcciAdmin@2026!` | `admin` |

> In development mode, MFA is enabled via RFC 6238 TOTP. The login screen displays a clearly marked `DEV-ONLY TOTP` helper note via the API's development-mode provisioning endpoint so local testing works without external SMS/apps. In production (`APP_ENV=production`), this helper is completely disabled.

### 4. Tests & Static Checks
```powershell
python -m pytest tests/ -v
cd frontend
npx knip
npx jscpd src
npx madge --circular --extensions ts,tsx src
npx vite-bundle-visualizer
```

## Option B — Docker Compose (PostgreSQL + Redis Streams + MinIO + API + Web)
When Docker Desktop is installed:
```powershell
docker compose -f infra/docker-compose.yml up --build
```
Generate local self-signed mTLS dev certificates with:
```powershell
python scripts/generate_dev_certs.py
```

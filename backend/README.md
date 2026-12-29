# FORENSIQx Backend (PC1)

Flask REST API backend for **FORENSIQx**, developed on branch `backend-development`.
Frontend UI is owned separately by PC2 and PC3 and is not modified here.

## Current Status

- **Phase 1 (Complete):** Repository and environment inspection.
- **Phase 2 (Complete):** Flask application factory, configuration system, extensions, logging with secret redaction, baseline security headers, standardized JSON response/error envelopes, health & readiness endpoints, storage directory scaffolding, and pytest foundation.
- **Pending Approval:** Phase 3 (PostgreSQL relational models and Alembic migrations).

## Setup (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Generate distinct secrets for `SECRET_KEY` and `JWT_SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Update `DATABASE_URL` in `backend/.env` with your PostgreSQL credentials.

## Running

```powershell
python run.py
```

Endpoints currently available:
- `GET /api/v1/health` — liveness check
- `GET /api/v1/health/ready` — live database, storage, and AI configuration readiness check (`503` when DB/storage is unavailable)

## Testing

```powershell
pytest
```

By default, `pytest` uses an isolated in-memory SQLite database when `TEST_DATABASE_URL` is unset. Set `TEST_DATABASE_URL` to a PostgreSQL database URI to run tests against PostgreSQL.

## Planned Architecture (Phases 3–8)

- `app/models/` — Relational PostgreSQL models & migrations (Phase 3)
- `app/api/auth.py` — Secure auth, MFA/TOTP, recovery codes, JWT refresh, RBAC (Phase 4)
- `app/api/cases.py` — Case & investigator management (Phase 4+)
- `app/api/evidence.py` — Multi-format upload, validation, SHA-256 DNA, working copies (Phase 5)
- `app/services/analysis/` — Contradiction Detective, What We Don't Know, Alternative Explanations, Blind Spot Detector, Time Machine (Phase 6)
- `app/services/reports/` — Truth Checker, Privacy Guardian, Report Diff, Multilingual Translator (EN/HI/MR) (Phase 7)
- `app/api/handover.py` — Secure One-Click Case Handover & receipts (Phase 8)

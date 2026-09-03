# Insurance Policy & Claim Management Platform

A FastAPI backend for managing customers, insurance plans, policies, beneficiaries,
premium payments, claims, claim documents, assessments, and settlements — built to the
17-level spec with clean architecture (routes → services → repositories → models).

## Quick start (local, SQLite, zero setup)

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # defaults are fine for local dev

uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/docs** for interactive Swagger UI (every endpoint, with
request/response schemas and a built-in "Authorize" button for JWT bearer tokens).

The very first request creates `insurance.db` (SQLite) and all tables automatically.
For a first run, hit the endpoints in this order from `/docs` or curl:

1. `POST /api/v1/auth/register` with `role: "super_admin"`
2. `POST /api/v1/auth/login` → copy `access_token`, click **Authorize** in Swagger and
   paste it (or send `Authorization: Bearer <token>` yourself)
3. `POST /api/v1/plans` → create a plan
4. `POST /api/v1/customers` → create a customer
5. `POST /api/v1/policies` → issue a policy (starts `Pending`)
6. `POST /api/v1/policies/{id}/premium-payment` with a successful payment → policy
   auto-activates
7. `POST /api/v1/claims` → file a claim against the now-active policy
8. `POST /api/v1/claims/{id}/submit` → move it to review
9. `POST /api/v1/claims/{id}/documents` (multipart upload) → `PUT /api/v1/documents/{id}/verify`
10. `POST /api/v1/claims/{id}/assessment` → `POST /api/v1/claims/{id}/approve`
11. `POST /api/v1/claims/{id}/settle`
12. `GET /api/v1/dashboard/summary` to see it all rolled up

## Running with Docker (Postgres)

```bash
docker compose up --build
```

This starts Postgres + the API, runs Alembic migrations automatically, and serves on
`http://localhost:8000`. (The Dockerfile/compose file are standard and were **not**
build-tested in the sandbox this was developed in, since it has no Docker daemon or
Docker Hub access — please validate on your machine and open an issue if anything
needs tweaking.)

## Running tests

```bash
pytest -v
```

11 tests cover auth (register/login/refresh-rotation/RBAC), plan validation, and a full
policy → payment → claim → document → assessment → approval → settlement lifecycle
test that exercises nearly every business rule in one pass.

## Architecture (Level 16)

```
app/
├── main.py            FastAPI app: middleware, exception handlers, router wiring
├── config.py           Settings (pydantic-settings, reads .env)
├── database.py          SQLAlchemy engine/session/Base
├── models/             SQLAlchemy ORM models (one file per domain area)
├── schemas/             Pydantic request/response models + validation rules
├── routes/              Thin FastAPI routers - auth only, no business logic
├── services/            All business rules and orchestration live here
├── repositories/        DB query layer (a generic BaseRepository + custom subclasses
│                        for entities that need filtering/search)
├── utils/               security (JWT/hashing), deps (auth/RBAC), exceptions,
│                        audit logging, pagination, rate limiting, ID generators
└── tests/                pytest suite (isolated SQLite test DB per test run)
```

Every route depends on `get_current_user` (JWT-authenticated) or `require_roles(...)`
(JWT + role check) from `utils/deps.py`. Business rules never live in routes — routes
only validate the request shape (via Pydantic) and call a service function.

## What's implemented, level by level

| Level | Status | Notes |
|---|---|---|
| 1. Auth & User Management | ✅ | JWT access + rotating refresh tokens, bcrypt hashing, 5 roles, activate/deactivate |
| 2. Insurance Plans | ✅ | Coverage>premium, premium>0, age-eligibility, inactive plans block purchase |
| 3. Customers | ✅ | Unique email/ID, DOB validation, policy history via reports |
| 4. Policies | ✅ | Eligibility check, activate/cancel, cancelled policies can't claim |
| 5. Beneficiaries | ✅ | Duplicate prevention, running total capped at 100%, exact-100% enforced at activation |
| 6. Premium Payments | ✅ | Duplicate `transaction_id` blocked, amount must match premium, failed payments never activate, overdue-policy helper |
| 7. Claims | ✅ | Active-policy-only, incident date within coverage window, amount ≤ coverage, duplicate-incident detection |
| 8. Claim Documents | ✅ | Extension allow-list, verify/reject flow, rejected doc reopens claim to "Documents Required" |
| 9. Claim Assessment | ✅ | Eligible amount capped by claim amount and policy coverage |
| 10. Approval & Settlement | ✅ | Approval requires verified docs + assessment; settlement capped at eligible amount; can't settle twice |
| 11. Policy Renewal | ✅ | New policy period from plan duration, renewal chain via `renewed_from_policy_id`, duplicate-renewal blocked |
| 12. Search/Filter/Pagination | ✅ | `page`/`limit` + relevant filters on policies, claims, payments |
| 13. Dashboard & Reports | ✅ | Summary counts + 6 report endpoints (policy-premium, customer history, settlements, agent performance, monthly premium, monthly claims) |
| 14. Notifications | ✅ (logged) | `BackgroundTasks` persist a `Notification` row and log; no real email/SMS provider wired up (see Bonus) |
| 15. Security & Integrity | ✅ | RBAC, hashing, FKs, unique constraints, DB transactions, global exception handlers, audit log, soft delete, CORS, rate limiting |
| 16. Clean Architecture | ✅ | As above |
| 17. DB & Performance | ✅ | SQLAlchemy ORM, SQLite by default / Postgres via `DATABASE_URL`, Alembic migration generated, indexes on FKs/status/lookup columns, `joinedload` used to avoid N+1 on policy/claim detail fetches |

### Bonus

Implemented: **API versioning** (`/api/v1`), **Docker & docker-compose**, **pytest**
suite (unit + integration-style lifecycle test).

Not implemented (flagged here rather than faked): Redis caching, Celery workers, PDF
generation for policy/settlement documents, Excel report export, real email/SMS
integration, WebSocket claim-status push. The architecture leaves clean seams for all
of these — e.g. `notification_service.notify()` is the one place you'd swap in a real
email provider or a Celery task, and `services/dashboard_service.py` is where you'd
add an Excel/PDF export using the existing query functions.

## Design decisions worth knowing about

- **Payment → activation**: a policy is created `Pending`. A **successful** premium
  payment auto-activates it; a `Failed` one never does. `POST /policies/{id}/activate`
  also exists for manual override, but still requires at least one successful payment
  on file (and, if beneficiaries exist, that they sum to exactly 100%).
- **"Overdue premium"**: the spec doesn't define a billing cycle, so this is
  implemented as "still `Pending` N days after creation" (`payment_service.list_overdue_policies`).
  This is a reasonable stand-in, not a fixed industry definition — tune `pending_days`
  or replace with your actual billing-cycle logic as needed.
- **Claim status flow**: `POST /claims` creates directly in `Submitted`.
  `POST /claims/{id}/submit` moves `Submitted`/`Documents Required` → `Under Review`.
  Generic `PUT /claims/{id}` allows only the same non-terminal transitions; `Approved`/
  `Rejected`/`Settled` are only reachable through their dedicated endpoints.
- **Document → approval gate**: a claim needs at least one uploaded document, all of
  them `Verified`, and an existing assessment before it can be approved.
- **`GET /settlements/{id}`**: per the spec this is ambiguous between a settlement ID
  and a claim ID; since settlements are 1:1 with claims, this is implemented keyed by
  **claim_id** (matches how `POST /claims/{id}/settle` is addressed).
- Soft delete (`is_deleted`) is used on `Customer` and `Policy` so payment/claim
  history is never actually destroyed; `Plan` deletion deactivates instead of deleting,
  since existing policies reference it.

## Roles

`super_admin`, `agent`, `claims_officer`, `finance_officer`, `customer` — enforced via
`require_roles(...)` per endpoint (see each route file for the exact mapping). A few
things a production system would add that this doesn't: row-level scoping (e.g. a
`customer` seeing only their own policies), and a proper `customer` ↔ `User` account
linking flow (the `Customer.user_id` FK exists for this but isn't populated automatically
on registration).

## Configuration

All settings are read from `.env` (see `.env.example`) via `app/config.py`:
`SECRET_KEY`, token lifetimes, `DATABASE_URL` (SQLite by default, Postgres string
for production), `UPLOAD_DIR`, allowed file extensions, CORS origins, and the rate
limit (requests/minute/IP — in-memory, single-process; swap for Redis in a
multi-worker deployment).

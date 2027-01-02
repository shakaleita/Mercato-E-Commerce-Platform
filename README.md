# Mercato — Digital Solution9 Engineering Portfolio


![Mercato — documented workflow diagram](docs/portfolio-cover.svg)

![Mercato running locally with synthetic sample data](docs/screenshot.png)


[العربية](README.ar.md) · English edition

<!-- DS9-discovery -->
**E-commerce platform with inventory and checkout — full-stack source code and local demo.**

React and FastAPI; product catalogue, order management, stock validation and transaction integrity. Explore the documented setup and scope before adapting it; local portfolio MVP, not a hosted production service.
<!-- /DS9-discovery -->

<!-- DS9-visitor-intro -->
**Checkout should protect stock — not simply create an order.**

Try the inventory and checkout workflow. Review stock validation and transaction handling, including the cancellation path described in the project.

[Local setup](#run-locally) · [Source ZIP](https://github.com/shakaleita/Mercato-E-Commerce-Platform/archive/refs/heads/main.zip) · [DS9 engineering portfolio](https://github.com/shakaleita)

**Start with the current authentication and setup instructions below, using synthetic data only.** These are local portfolio MVPs; read the operational limitations before exposing any service. If this project helps you, star the repository or leave a reproducible suggestion.
<!-- /DS9-visitor-intro -->


## v0.6: Maintenance and verification upgrade

- **Dependency currency:** uvicorn ≥0.54, httpx ≥0.28.1, python-multipart ≥0.0.33, Vite 8 and GitHub Actions v7 — reviewed and merged from the Dependabot queue after local test verification.
- **Expanded regression suite:** login throttling, logout / logout-all session revocation, API boundary validation, single-checkout idempotency conflicts, cart atomicity on missing products and SPA serving.
- **CI matrix:** backend tests now run on Python 3.12 and 3.13.
- **Single-origin deployment:** the API can serve the built React frontend directly (`frontend/dist`), so `SameSite=strict` session cookies work in production without cross-origin CORS. A [Render blueprint](render.yaml) is included for self-hosting; no hosted demo is claimed.

## v0.5: Engineering upgrade

**Current authentication:** First owner registration requires a server-configured `OWNER_SETUP_TOKEN`. Protected API routes use an HTTP-only session cookie. Owner password changes revoke all active sessions. In production mode (`APP_ENV=production`), the cookie is always `Secure`, even if `COOKIE_SECURE=0` is mistakenly configured. Local HTTP demos should leave `APP_ENV` unset. This is **single-owner demo access**, not organisation RBAC.


**Current documented features:** Idempotent checkout, cancellable orders and atomic stock restoration.

**Security:** owner-only session authentication, password hashing, session revocation and an operator-provided first-account token (`OWNER_SETUP_TOKEN`) now protect the API. Create a unique 24+ character token in your local environment before initial registration. No real user/client data should be entered.

**Run locally:** In `backend/`, install `requirements.txt`, set `OWNER_SETUP_TOKEN` to a random secret (for example, generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"`), then run `uvicorn main:app --reload`. In `frontend/`, run `npm install` and `npm run dev`. Register the first owner with the same setup token in the login screen. Afterward, additional registration is disabled. Run tests using `cd backend && python -m pytest -q`.

**Scope:** This is a local portfolio MVP, not a deployment-ready, multi-user, audited production service. Production mode (`APP_ENV=production`) now forces secure cookies; use real HTTPS and complete a deployment security review before exposing any service. Previous notes below describe earlier releases and may not reflect the current authentication behavior.

---

# Mercato

> Commerce inventory & order processing

**Status:** Working local portfolio MVP, not a production-ready SaaS. The UI and API persist data in a local SQLite database.


## What's new in v0.3

**Focus:** order lifecycle and inventory replenishment.

- Transactional checkout and insufficient-stock protection
- Order-history API with joined product names
- Validated stock replenishment endpoint

The **Advanced tools** panel on the dashboard exercises the new API endpoints. The backend smoke tests now include a regression test for this functionality.

## Architecture

```mermaid
flowchart LR
    UI[React + Vite dashboard] --> API[FastAPI REST API]
    API --> DB[(Local SQLite database)]
    Tests[pytest integration tests] --> API
```

The app is a **single-owner authenticated local MVP**, not an enterprise multi-tenant production service. It does not implement separate user/tenant roles. Use synthetic data only.

## GitHub repository description

> E-commerce inventory, transactional checkout and queryable order history.

## Main v0.3 APIs

- Standard: `GET /api/health`, `GET /api/items`, `POST /api/items`, `GET /api/summary`
- `POST /api/products/{product_id}/restock`
- `GET /api/orders`

## Portfolio story

**Engineering focus:** Transaction-safe checkout, stock control.  
**Implemented features:** product listing, inventory and atomic checkout.

## Stack

- **Frontend:** React 19, Vite, vanilla CSS, responsive dashboard
- **Backend:** Python 3.11+, FastAPI, SQLite, OpenAPI / Swagger
- **Testing:** pytest, FastAPI TestClient (basic API smoke tests)

## Run locally

Use **two terminals**:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** and view API documentation at **http://localhost:8000/docs**.

## Sample data

```bash
cd backend
python seed_demo.py
```

Inserts synthetic records into an empty local database.

## Tests

```bash
cd backend
python -m pytest -q
```

## Suggested portfolio extensions

- Extend owner-only login into reviewed multi-user authorisation and role-based permissions
- Move to PostgreSQL with managed migrations
- Extend integration and browser test coverage
- Add GitHub Actions, container deployment, monitoring and observability
- Conduct accessibility and security review before any public production deployment

## Security / limitations

This MVP now implements single-owner login, hashed passwords, session revocation, basic login throttling and mutation audit records. It does **not** implement multi-user authorisation, distributed rate limiting or audited production hardening. Use **synthetic demonstration data only**, especially for medical and client-oriented projects. Payments, real medical data, and LLM integrations are intentionally **not** implemented. Do not claim otherwise on your CV.

## Deploy your own instance

The repository ships a [Render blueprint](render.yaml) that builds the React frontend and serves it from the FastAPI process on one origin (required for `SameSite=strict` session cookies):

1. Fork this repository and create a new Blueprint instance on Render pointing at your fork.
2. Set `CORS_ORIGINS` to your service URL (for example `https://your-service.onrender.com`) when prompted.
3. After the first deploy, read the generated `OWNER_SETUP_TOKEN` from the service environment and register the owner account.

`APP_ENV=production` forces `Secure` cookies; Render terminates HTTPS for you. This remains a single-owner demonstration deployment — complete a security review before entering any real data.

## License

MIT. See LICENSE.

---

## Portfolio showcase & quality checks

[![Portfolio quality checks](https://github.com/shakaleita/Mercato-E-Commerce-Platform/actions/workflows/portfolio-checks.yml/badge.svg)](https://github.com/shakaleita/Mercato-E-Commerce-Platform/actions/workflows/portfolio-checks.yml)

**Engineering focus:** Inventory management, order lifecycle, and restocking.

Part of my [10-project full-stack engineering portfolio](https://github.com/shakaleita/teamforge-saas/blob/main/PORTFOLIO.md). Browse the full collection for related domain projects and engineering trade-offs.

**Project status:** Local portfolio MVP. CI exercises backend tests and the frontend build; an automated check does not imply production security or a deployed demo. The current source includes owner-only authentication, password rotation and session revocation. Older version notes are preserved for historical context.


## SQLite recovery lab

The repository includes a standalone Python 3 utility for verifying an existing SQLite database and creating a separate verified copy.

```bash
python tools/sqlite_recovery.py verify /path/to/database.sqlite
python tools/sqlite_recovery.py snapshot /path/to/database.sqlite /path/to/new-backup.sqlite
python tools/sqlite_recovery.py self-test
```

**Stop the application and all database writers first.** Use a trusted, local, ordinary SQLite file; the tool refuses WAL, SHM and rollback-journal sidecars. Never delete those files manually to make a check pass. The destination must be a new filename in an existing directory. Keep copies private: they may include credentials, sessions and other data. The utility checks SQLite structure, declared foreign keys and the copied file's SHA-256. It does not establish application-level recoverability, encrypt data or replace a database-specific restore drill. If a copy fails, do not use its partial output. For MySQL or another database engine use its supported backup tools instead. [Recovery CI](.github/workflows/sqlite-recovery.yml).

# Changelog

## 0.6.0

- Merged Dependabot upgrades after local verification: uvicorn, httpx, python-multipart, Vite 8, GitHub Actions v7.
- Added hardening regression tests (throttling, session revocation, boundary validation, idempotency conflicts, cart atomicity, SPA serving).
- CI runs the backend suite on Python 3.12 and 3.13.
- Single-origin production serving of the built frontend plus a Render blueprint.
- Bounded product name/category length; removed a documentation copy-paste error.

## 0.3.0

- Order lifecycle and inventory replenishment.
- New Advanced tools React interface.
- Expanded regression tests, architecture notes, and full-stack CI workflow.

## 0.1.0

- Initial local portfolio demo with React and FastAPI.

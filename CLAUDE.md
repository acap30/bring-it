# Bringit

Real-time multiplayer web game: players in private rooms get a target object each round and race to show it to their webcam. Object detection runs in the browser, and the first valid detection wins the round. Rooms have live video, text chat, an activity feed and a shared Room Settings document with pessimistic locking.

These docs are the source of truth. Read the relevant one before starting a milestone or feature:

- [docs/requirements.md](docs/requirements.md): what the app must do
- [docs/architecture.md](docs/architecture.md): stack, layers, data model, real-time design
- [docs/implementation-plan.md](docs/implementation-plan.md): milestones M1–M9 (plus M3b), branching, progress

## Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, Vitest
- **Backend:** Python, FastAPI, SQLAlchemy, Alembic, MySQL, RabbitMQ, Pytest
- **Real-time:** WebSockets (client sync and WebRTC signaling), WebRTC P2P mesh (video only, no audio)
- **Detection:** TensorFlow.js with COCO-SSD, in the browser

## Status and commands

M1 is done. M2 is implemented: the backend (users, JWT auth with refresh-token rotation) and the frontend (routing, login/register, auth state). M3 is done: rooms can be created, joined by code or link, and left, with host transfer and a player limit. M3b is done: visitors can join a room as a guest without an account; a guest is limited to that room and loses access when it ends. M4 (Room Settings and locking) is next.

### Frontend

Run from `frontend/` (needs `frontend/.env`; copy it from `.env.example`):

- Install: `npm install`
- Run: `npm run dev`
- Test: `npm test` (Vitest; write tests only for crucial behavior, none for placeholder UI)
- Build: `npm run build`
- Lint: `npm run lint`

Tailwind CSS v4 runs through the `@tailwindcss/vite` plugin (no `tailwind.config.js`). Theme colors are defined once in `src/index.css` (`@theme`); use the tokens (`bg-primary`, `text-muted`, …) instead of raw palette colors. Typed env vars are declared in `src/vite-env.d.ts`; only `VITE_`-prefixed vars reach the browser.

Backend calls go through `src/lib/api.ts` (`apiRequest`, with `auth: true` for protected endpoints); never call `fetch` directly or start a token refresh elsewhere. Auth state comes from `useAuth()` (`src/features/auth/authContext.ts`). The home and room pages are public and handle the logged-out state themselves; `/login` and `/register` go under `GuestOnly` in `src/App.tsx`, which sends away only users with an account. Room guests are also `authenticated`, so check `user.is_guest` wherever an account is required. To bring a user back after login, link to `/login` with router state `{ returnTo, resume }` (see `routeGuards.tsx`). Vitest runs in jsdom.

Shared component classes (`btn-primary`, `btn-secondary`, `form-card`) are defined in `src/index.css`. Room calls go through `src/features/rooms/roomsApi.ts`.

### Backend

Run from `backend/` with the venv active (needs `backend/.env`; copy it from `.env.example`):

- Install: `pip install -r requirements-dev.txt`
- Run: `uvicorn app.main:app --reload`
- Test: `pytest`. Integration tests run when `DB_USER`/`DB_PASSWORD` are exported, and only against `TEST_DB_NAME` (default `bringit_test`, must exist). It is migrated automatically.
- Lint: `ruff check .`
- Migrate: `alembic upgrade head` (run it on the dev DB after pulling new migrations; the app refuses to start while the DB revision differs from the code; `SKIP_SCHEMA_CHECK=true` overrides this)
- New migration: `alembic revision --autogenerate -m "<message>"` (review the generated file before committing)

Configuration lives in `app/core/config.py` (pydantic-settings). The DB URL is built from `DB_*` env vars. `JWT_SECRET_KEY` is required (see `.env.example`). DB access is **sync** SQLAlchemy 2.0 with PyMySQL, at `READ COMMITTED` isolation: to check and change shared state, lock the row first (`..._for_update`), then read.

Use cases live in `app/application/`, rules and ports (Protocols, domain errors) in `app/domain/`, SQLAlchemy models, repositories and the unit of work in `app/infrastructure/database/`. Protected routes take a `CurrentUser` parameter (`app/api/dependencies.py`). Tests swap the database for `tests/fakes.FakeUnitOfWork` via `app.dependency_overrides[get_uow]`.

Models inherit `Base` from `app/infrastructure/database/base.py`, which carries the constraint naming convention. `alembic/env.py` takes the DB URL from settings (none goes in `alembic.ini`), and a model module has to be imported there before autogenerate can see its tables.

## Hard rules

- **The backend is authoritative** for permissions, room membership, game and round state, timers, target selection, scoring and winners. Frontend checks are only for UX and never count as authorization.
- **Layering:** the domain layer must not import FastAPI, SQLAlchemy, RabbitMQ or WebSocket code. Keep API routes thin and put use cases in the application services.
- **Room Settings lock:** enforced on the backend, a single owner at a time, a FIFO waiting queue and atomic transfer. Handle disconnects, duplicate open/close requests and stale locks. The lock is independent of the host role.
- **One winner per round**, even when valid submissions arrive at almost the same moment. Use transactional or atomic checks.
- **WebSockets are for clients; RabbitMQ is backend-internal.** Don't use one in place of the other. RabbitMQ consumers must be idempotent (use event IDs).
- **Never send camera frames to the backend.** Submit only detection results (label, confidence), and the backend re-validates them.
- **Schema changes go through Alembic migrations only.**
- **Design patterns:** State (game lifecycle), Command (selected operations), Strategy (detection validation). Use them where they solve a real problem, not for decoration.
- **Keep it lean:** no empty directories, no speculative abstractions, and no new dependencies or infrastructure (Redis, microservices, SFU) without a concrete need. Don't build future milestones early.
- **Never commit `.env` or secrets.** Put example values in `.env.example`.

## Git workflow

- `main` is stable, `dev` is the integration branch, and `feature/*` branches are created from `dev`.
- Pull requests target `dev`. Merge `dev` into `main` once it's stable.
- As work progresses, update the checkboxes and decisions in `docs/implementation-plan.md`.

## Personal notes

Put machine-specific or personal instructions in `CLAUDE.local.md`, which is gitignored and not shared.

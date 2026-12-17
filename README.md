# Bringit

Real-time multiplayer web game: players in private rooms race to show a target object to their webcam, detected in the browser.

See [docs/](docs/) for requirements, architecture and the implementation plan.

## Frontend

React, TypeScript, Vite, Tailwind CSS and Vitest, in [frontend/](frontend/).

**Prerequisites:** Node.js 20+ and npm.

```bash
cd frontend
cp .env.example .env   # then adjust values if needed
npm install
npm run dev            # start the dev server
```

Other commands (from `frontend/`):

| Command          | What it does                       |
| ---------------- | ---------------------------------- |
| `npm test`       | Run tests with Vitest (watch mode) |
| `npm run build`  | Type-check and build for production |
| `npm run lint`   | Run ESLint                         |
| `npm run preview`| Serve the production build locally |

## Backend

FastAPI, SQLAlchemy and MySQL, in [backend/](backend/).

**Prerequisites:** Python 3.12+ and a running MySQL server.

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env          # then set your DB_* values
uvicorn app.main:app --reload # start the API on http://localhost:8000
```

Check it's running: open http://localhost:8000/health (it also reports whether the database is reachable). Interactive API docs are at http://localhost:8000/docs.

Other commands (from `backend/`, with the venv active):

| Command                       | What it does                                    |
| ----------------------------- | ----------------------------------------------- |
| `pytest`                      | Run all tests                                   |
| `pytest -m "not integration"` | Run tests that don't need a live MySQL database |
| `ruff check .`                | Lint                                            |

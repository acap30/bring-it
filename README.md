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

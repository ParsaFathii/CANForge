# CANForge web dashboard

React + TypeScript + Vite dashboard for CANForge, an educational CAN bus
simulator. It shows live CAN traffic, decoded signals, virtual ECUs, replay,
UDS-style diagnostics and session logs. All data is synthetic; the app never
connects to a real vehicle.

The dashboard talks to the FastAPI backend (REST under `/api/v1`, WebSocket at
`/ws`). If the backend is unreachable, or demo mode is enabled in Settings, it
falls back to a deterministic in-browser demo engine.

## Requirements

- Node.js and npm (Vite 8 needs Node 20.19+ or 22.12+; the repo is built with Node 24)

## Running

```bash
npm install     # install dependencies
npm run dev     # dev server on http://localhost:5173
npm test        # vitest (watch mode); npx vitest run for a single pass
npm run lint    # oxlint
npm run build   # type-check (tsc -b) and production build into dist/
```

The dev server proxies `/api` and `/ws` to `http://localhost:8000`, so start
the backend first for live data. The production build is a static bundle in
`dist/` with no custom base path.

## Source layout

- `src/pages/`: one component per route (dashboard, monitor, frames, signals, ECUs, replay, diagnostics, statistics, logs, settings)
- `src/components/`: shared UI and CAN-specific components
- `src/demo/`: deterministic demo engine and bundled demo database
- `src/api/` and `src/ws/`: REST client and live WebSocket feed
- `src/store/`: zustand stores

CANForge is licensed under Apache-2.0, Copyright © 2026 Parsa Fathi.

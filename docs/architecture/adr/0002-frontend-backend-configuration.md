# ADR-0002: Frontend-to-backend configuration is explicit and probed

Date: 2026-11-06 · Status: accepted

## Context
The mandatory UI deployment is the static GitHub Pages build at
`/maages/`; the Python API and Worker are deployed elsewhere or run
locally. `window.location.origin` on Pages is *not* a backend.

## Decision
- Backend base: explicit settings only — `VITE_API_BASE` (build time)
  or the user's Settings value (localStorage). Every candidate,
  including the page origin when it is http(s) and the local default,
  must pass an `/api/health` probe before it is used; nothing is
  assumed (P2.9).
- Relay URL: `VITE_RELAY_URL` build default + Settings override.
- With no reachable backend the UI shows an actionable
  "No backend connected" state instead of silently failing.
- Client-exposed `VITE_*` variables are public by definition; secrets
  must never be placed in them (enforced by documentation, since Vite
  cannot know what is secret).

## Consequences
- One health probe of latency at startup buys independence from any
  deployment topology; Pages, local server, and remote API can each
  move without rebuilding the others.
- Deviations: local development keeps the zero-config fallback to
  `http://127.0.0.1:8765`, still probe-gated.

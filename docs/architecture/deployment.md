# Maages deployment boundaries

Three artifacts deploy **independently**; none of them requires the
others. Configuration lives at each edge, never baked into another
component.

## 1. Static frontend (GitHub Pages)

- Build: `npm --prefix web run build` (typecheck-gated) then publish
  `web/dist` with pages.yml.
- Base path: Vite builds with a **relative** asset base (`"./"`,
  overridable via `VITE_BASE`). The same bundle therefore works at
  `https://<user>.github.io/maages/` and when served by the Python
  server at `/` — no Pages-specific rebuild needed. SPA routing uses no
  router (single page + modals), so refreshes on Pages always land on
  the app.
- Client env vars (all public by design — Vite exposes `VITE_*` into
  the bundle; **never put secrets in them**):
  - `VITE_API_BASE` — remote Python API base URL for deployments that
    do not run the server on the browsing machine. Empty = auto-detect
    (see engine rules below).
  - `VITE_RELAY_URL` — deployment-wide relay default; a user's Settings
    value takes precedence.

## 2. Python API (self-hosted, any machine)

- Start: `python main.py --server` (127.0.0.1:8765 by default; also
  serves `web/dist` at `/` when built — same-origin mode needs no CORS).
- Env vars: `MAAGES_CORS_ORIGINS` (comma-separated allowlist, default
  `*` for local dev; set explicitly in production), `MAAGES_WEB_DIST`
  (SPA directory), and the `MAAGES_MAX_*` / timeout resource bounds in
  `src/meta_images/config.py`.
- The frontend never assumes the page origin is the backend: every API
  base candidate (saved setting, `VITE_API_BASE`, page origin, local
  dev default) must answer `GET /api/health` before use. If nothing
  answers and no relay is configured, the UI says so with actionable
  steps instead of silently calling the Pages origin.

## 3. Cloudflare Worker relay (optional, per-user)

- Source: `web/worker/meta-images-proxy.worker.js` with a committed
  `web/worker/wrangler.toml`; deployed by whoever uses relay mode, either
  via the one-click Deploy to Cloudflare button (which reads the config
  from that subdirectory) or with wrangler directly (README has the
  setup). The Settings UI normalizes a pasted worker URL into the
  `?url={url}` template and probes the relay before saving it. Checks:
  `npm --prefix web run test:worker`.
- Relay mode needs neither the Python server nor any same-origin
  assumption; the Pages build + a personal worker is a complete
  deployment.

## Wiring the three together

| Scenario | Frontend | API | Relay |
|----------|----------|-----|-------|
| Local dev | `python main.py --server` serves dist | same-origin | not used |
| Pages + local server | Pages build | `python main.py --server` on the browsing machine | not used |
| Pages + remote server | Pages build with `VITE_API_BASE` | hosted anywhere reachable | not used |
| Pages only (no Python) | Pages build, relay URL in Settings or `VITE_RELAY_URL` | not deployed | Worker |

Release/versioning policy lives in CONTRIBUTING.md; this doc only
covers runtime configuration.

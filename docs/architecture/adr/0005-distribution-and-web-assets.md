# ADR-0005: One Python distribution; web build is optional and unbundled

Date: 2026-11-06 · Status: accepted

## Context
The product is one repo with three deployables (Pages frontend,
Python CLI+API, Worker). The import namespace `meta_images` and
distribution name `meta-images` predate the Maages brand; task.md
forbids renaming them without an explicit migration decision, and the
MIT attribution to motebaya must persist.

## Decision
- The wheel ships Python only — `web/` is never packaged into the
  distribution; `--server` serves `web/dist` from a checkout or the
  path in `MAAGES_WEB_DIST`. Without a dist directory the root route
  serves a JSON hint instead.
- CLI-only installs work from the same wheel; fastapi/uvicorn are
  imported lazily so the extraction path needs only curl_cffi at
  runtime (server deps are declared for now — acceptable for a local
  tool; revisit if CLI install weight becomes a real complaint).
- `web/package.json` is `"private": true` — an internal package whose
  version tracks the app version by policy (release workflow checks
  all three manifests against the tag).
- Brand name in docs/README is Maages; package names unchanged.

## Consequences
- No breaking import migration for existing users.
- Release artifacts: wheel + sdist + optional static `dist/` bundle as
  release assets, never mixed.

# Maages architecture

This document records the layer boundaries the codebase actually uses
(Phase 2, P2.1/P2.4). It describes the existing structure — modules were
not moved to match a diagram; each boundary already had a distinct,
tested responsibility.

## Python backend (`src/meta_images/`)

### Domain — `core/models.py`, `core/extractor.py`

Pure dataclasses (`Post`, `ImageRef`) plus the `Platform` literal and
`REFERER_BY_PLATFORM`. Imports only `dataclasses`/`typing` — no FastAPI,
HTTP clients, filesystem paths, or framework concepts. `core/extractor.py`
defines the runtime-checkable `Extractor` protocol (`PLATFORM`,
`parse(session, url) -> Post`) and pins the failure convention:
`ValueError` = URL shape rejected, `RuntimeError` = fetch/parse failure.

API DTOs are deliberately separate: `Post.to_dict()` is the wire shape
(camelCase: `sourceUrl`, `postId`), while `Post.slug` stays a raw
`platform/author/post_id` path — sanitization is the storage layer's job.
A test keeps `Platform.__args__` and `REFERER_BY_PLATFORM` in lockstep
with `PLATFORMS`.

### Application services — `services.py`

Use-case orchestration shared by CLI and API: `parse_batch` (extraction)
and `build_archive` (archive creation with limits and guaranteed temp-file
cleanup), plus client-safe `error_text`. Neither the CLI nor the routes
reimplement these workflows.

### Infrastructure

- **HTTP transport & policy** — `core/http.py` (session, retries),
  `core/netguard.py` (SSRF allowlist + capped fetch), `core/retries.py`
  (typed `FetchFailure` kinds, backoff, Retry-After), `core/limits.py`
  (env-tunable resource bounds).
- **Platform extractor adapters** — `core/facebook.py`,
  `core/threads.py`, `core/instagram.py`, `core/pinterest.py`, kept
  separate per platform; `core/registry.py` dispatches through the
  extractor contract and asserts `key == adapter.PLATFORM` at import.
- **Filesystem persistence & manifest serialization** — `storage.py`
  (path containment via `resolve_within`, sanitizing slugs, manifest
  schema v2 with counts and `present` flags).
- **Archive implementation** — `services.build_archive` +
  `downloader.collect_zip_items` (download strategies for FS and ZIP
  behind one validated fetch boundary).
- **Download orchestration** — `downloader.py` (concurrency, caps,
  dedupe; sync entry points guarded against nested event loops, `_async`
  variants for awaitable use).

### Interfaces

- `cli.py` — arguments, terminal presentation, invocation only
  (`run_server` just imports the app factory).
- `api/` — `app.py` is the single application factory (CORS and SPA dist
  configurable via `MAAGES_CORS_ORIGINS` / `MAAGES_WEB_DIST`);
  `routes.py` translates HTTP in/out (codes, headers, background temp
  cleanup) with no workflow logic; `schemas.py` holds request contracts
  (`UrlsRequest`).

## Frontend (`web/src/`)

- `lib/engine.ts` — the single backend seam (`createEngine()` with
  server / relay modes); `lib/validate.ts` classifies and validates URLs
  client-side, `lib/parse.ts` extracts in relay mode, `lib/zip.ts` packs
  archives in relay mode with structured partial-failure results
  mirroring the server naming.
- `App.tsx` — feature orchestration (extraction, downloads, history,
  settings, viewer); reusable visual pieces (`PostCard.tsx`,
  `Lightbox.tsx`, `HistoryModal.tsx`, `ResultViews.tsx`,
  `ProgressSection.tsx`) stay presentational.
- `web/worker/` (Cloudflare Worker relay, checked by
  `web/scripts/test-worker.mjs`) is deployed independently of both the
  Pages frontend and the Python API; each has its own configuration
  surface (see `docs/architecture/deployment.md`).

## Cross-language contract

Python (`core/validation.py` + `core/registry.detect_platform`) and
TypeScript (`web/src/lib/validate.ts`) both classify and validate post
URLs, intentionally, for their own environments. The shared sanitized
corpus `tests/fixtures/url_cases.json` is executed by both
`tests/test_url_parity.py` (pytest) and `web/scripts/test-parity.mjs`
(`npm run test:parity` — same file, same cases), so a shape-rule fix on
one side cannot silently drift from the other. Deliberately **outside**
the contract: Python raises `ValueError` with curated message text while
TypeScript returns a `{valid, reason}` record — the *wording* of client
errors differs by design; only `valid` + `platform` are pinned.

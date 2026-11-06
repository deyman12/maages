# Maages architecture

This document records the layer boundaries the codebase actually uses.
The package layout follows the target architecture in `task.md` §2
(domain / application / infrastructure / interfaces + `config.py`);
each module lives where its responsibility is, not to fill a diagram —
the layout commit (4476b56) moved code with behavior-preserving imports
only (the then-176 offline tests passed unchanged).

```text
src/meta_images/
├── config.py                 env-tunable limits + API deployment config
├── domain/
│   ├── enums.py              PLATFORMS, Platform
│   ├── exceptions.py         ValidationError(ValueError),
│   │                         ExtractionError(RuntimeError)
│   ├── models/               Post, ImageRef (wire shape = to_dict)
│   └── contracts/            Extractor protocol; URL rules
│                             (detect_platform + validate_url)
├── application/
│   ├── dto/                  ArchiveResult
│   └── services/             extraction (parse_batch), downloading
│                             (download_post), archive (collect_zip_items,
│                             build_archive), common (error_text, run_sync)
├── infrastructure/
│   ├── http/                 client (session), fetch (validated image
│   │                         fetch + retries), netguard (SSRF), retries
│   ├── extractors/           registry + platforms/{facebook,threads,
│   │                         instagram,pinterest} (adapters stay separate)
│   ├── storage/              paths (sanitize/resolve_within), manifest
│   └── archives/             zip_writer (ZipArchive temp-file mechanics)
└── interfaces/
    ├── cli/                  argparse + terminal presentation
    └── http/                 app factory, schemas, routes/endpoints
```

## Dependency direction

Interfaces → application services → domain. Infrastructure adapters
depend on the domain (models, contracts) and implement the work the
application services orchestrate; the services import infrastructure
concretely — there is exactly one implementation per boundary today, so
ports/DI would be speculative (see ADR-0003). The domain imports only
the standard library; a test keeps `Platform.__args__`, `PLATFORMS` and
`REFERER_BY_PLATFORM` in lockstep.

### Domain — `domain/`

Pure dataclasses (`Post`, `ImageRef`) plus the `Platform` literal
(`enums.py`) and named exceptions (`exceptions.py` — subclasses of the
historical `ValueError`/`RuntimeError`, so the failure convention of
P2.1 is unchanged and now nameable). `contracts/extractor.py` defines
the runtime-checkable `Extractor` protocol (`PLATFORM`,
`parse(session, url) -> Post`). `contracts/url_validation.py` holds the
whole URL contract — `detect_platform` and shape `PATTERNS` — because
classifying a post URL is domain knowledge, not registry internals;
this also removed the old validation↔registry lazy-import cycle.

API DTOs are deliberately separate: `Post.to_dict()` is the wire shape
(camelCase: `sourceUrl`, `postId`), while `Post.slug` stays a raw
`platform/author/post_id` path — sanitization is the storage layer's job.

### Application — `application/`

Use-case orchestration shared by CLI and API. `services/extraction.py`
(`parse_batch`), `services/downloading.py` (`download_post`, FS strategy
+ manifest counts), `services/archive.py` (`collect_zip_items`,
`build_archive` with caps and guaranteed temp-file cleanup);
`dto/archive.py` holds `ArchiveResult`; `services/common.py` holds the
client-safe `error_text` and the event-loop guard. Neither the CLI nor
the routes reimplement these workflows.

### Infrastructure — `infrastructure/`

- **HTTP** — `http/client.py` (anonymous session, HTML helpers),
  `http/fetch.py` (the single validated image-fetch boundary shared by
  both download strategies), `http/netguard.py` (SSRF allowlist +
  capped fetch), `http/retries.py` (typed `FetchFailure` kinds, backoff,
  Retry-After).
- **Extractors** — `extractors/platforms/{facebook,threads,instagram,
  pinterest}.py`, kept separate per platform; `extractors/registry.py`
  dispatches through the extractor contract and asserts
  `key == adapter.PLATFORM` at import.
- **Storage** — `storage/paths.py` (sanitize, `resolve_within`
  containment, safe slugs), `storage/manifest.py` (schema v2 counts +
  `present` flags).
- **Archives** — `archives/zip_writer.py` (`ZipArchive`: temp-file +
  zipfile lifecycle only; caps are the application's decision).

Resource bounds and deployment env vars live in `config.py`
(`MAAGES_MAX_*`, `MAAGES_TIMEOUT_SECONDS`, `MAAGES_CORS_ORIGINS`,
`MAAGES_WEB_DIST`).

### Interfaces — `interfaces/`

- `cli/main.py` — arguments, terminal presentation, invocation only
  (`run_server` just imports the app factory).
- `http/` — `app.py` is the single application factory;
  `routes/endpoints.py` translates HTTP in/out (codes, headers,
  background temp cleanup) with no workflow logic; `schemas.py` holds
  request contracts (`UrlsRequest`).

## Frontend (`web/src/`)

Feature-oriented layout (same §2 direction):

```text
web/src/
├── app/            App.tsx (wiring + layout), main.tsx
├── components/     shared visual pieces (ProgressSection)
├── features/
│   ├── extraction/ useExtraction + doFetch workflow
│   ├── downloads/  useDownloads, zip.ts (relay ZIP builder)
│   ├── history/    useHistory, history.ts, HistoryModal
│   ├── settings/   useConnection, SettingsModal
│   └── viewer/     PostCard, ResultViews, Lightbox
├── services/       engine.ts (createEngine), parse.ts, validate.ts
├── types/          types.ts (domain + wire DTO types)
└── lib/            generic hooks (useTheme, useViewStyle), errors.ts
```

- `services/engine.ts` is the single backend seam (`createEngine()` with
  server / relay modes); `services/validate.ts` classifies and validates
  URLs client-side, `services/parse.ts` extracts in relay mode,
  `features/downloads/zip.ts` packs archives in relay mode with
  structured partial-failure results mirroring the server naming.
- `web/worker/` (Cloudflare Worker relay, checked by
  `web/scripts/test-worker.mjs`) is deployed independently of both the
  Pages frontend and the Python API; each has its own configuration
  surface (see `deployment.md`, ADR-0001).

## Tests (`tests/`)

`unit/` (models, contracts, parsers, netguard, retries, paths, CLI
args), `integration/` (orchestration, manifest scenarios, resource-limit
enforcement), `contract/` (HTTP API input contracts, Python↔TS URL
parity). All offline tests are deterministic and network-free; the
live browser e2e stays separate (see `docs/development/index.md`).

## Cross-language contract

Python (`domain/contracts/url_validation.py`) and TypeScript
(`web/src/services/validate.ts`) both classify and validate post URLs,
intentionally, for their own environments. The shared sanitized corpus
`tests/fixtures/url_cases.json` is executed by both
`tests/contract/test_url_parity.py` (pytest) and
`web/scripts/test-parity.mjs` (`npm run test:parity` — same file, same
cases), so a shape-rule fix on one side cannot silently drift from the
other. Deliberately **outside** the contract: Python raises
`ValidationError(ValueError)` with curated message text while TypeScript
returns a `{valid, reason}` record — the *wording* of client errors
differs by design; only `valid` + `platform` are pinned.

## Decision records

See `adr/` — ADR-0001 (API vs Worker responsibilities), ADR-0002
(frontend-to-backend configuration), ADR-0003 (layer boundaries and
this package layout), ADR-0004 (manifest compatibility), ADR-0005
(distribution and web asset packaging).

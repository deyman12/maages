# Development guide

## Environment

- Python 3.10+ (the packaging floor; CI also runs 3.12), Node 22+.
- Install: `pip install -r requirements-dev.txt` (runtime + pytest,
  ruff, mypy, build, pip-audit — the exact set CI uses).
- Frontend: `npm --prefix web ci` (never `npm install` for
  reproducibility; `web/package-lock.json` is the source of truth).

## Running the app locally

- CLI: `python main.py <post-url> [...]` (output resolution:
  `-o` > `MAAGES_OUTPUT_DIR` > checkout `downloads/` > cwd).
- Web: build once (`npm --prefix web run build`), then
  `python main.py --server` and open `http://127.0.0.1:8765`.
  The API and SPA are same-origin there — no CORS involved.

## Quality gates (what CI runs, in order)

| Gate | Command | Notes |
|------|---------|-------|
| Python lint | `ruff check src tests main.py` | E,W,F,I,UP,B,C4,SIM,RET @ 100 cols |
| Python format | `ruff format --check src tests main.py` | repo was normalized once (P3.1) |
| Types | `mypy` | strict on the domain + application core (8 files listed in `pyproject.toml`); legacy modules excluded per-module — convert one at a time, never widen the exclusion |
| Compile | `python -m compileall -q src main.py` | |
| Tests | `python -m pytest tests/ -q` | 177 offline cases, no network (HTTP tests need the `server` extra: `pip install ".[server]"` — `requirements-dev.txt` includes it) |
| Dependency audit | `python -m pip_audit -r requirements.txt` + `npm --prefix web audit --audit-level=high` | vulnerability gates (P3.3); verified 0 findings locally 2026-11-06 |
| Package | `python -m build` | wheel + sdist must build |
| Frontend | `npm run typecheck && npm run build` (in `web/`) | build is typecheck-gated |
| Contract | `npm run test:parity` | same `tests/fixtures/url_cases.json` corpus as `tests/contract/test_url_parity.py` — change one validator side, update the corpus deliberately |
| ZIP / Worker | `npm run test:zip`, `npm run test:worker` | deterministic, no browser |
| JS parsers | `node --experimental-strip-types web/scripts/validate.mjs reports/fixtures` | needs the gitignored local fixture dir |

Live-browser e2e (`npm run test:e2e` / `node web/scripts/e2e.mjs`)
requires a running `python main.py --server` **and** real public posts;
it hits Facebook/Threads/Instagram/Pinterest and is therefore excluded
from PR CI. Run it manually before behavior changes to the UI flows are
considered done.

## Testing rules

- Tests must not need the network; parsers run against tracked
  fixtures (`tests/fixtures/`). Missing fixtures fail — never skip.
- Upstream pages are flaky (shell pages, signed URLs expiring):
  transient failures are handled by `infrastructure/http/retries.py`,
  not by making tests live-dependent.

## Workflow conventions

- Conventional commits (`feat|fix|refactor|test|docs|chore(scope): …`).
- SemVer + `CHANGELOG.md` section per release; `pyproject.toml`,
  `src/meta_images/__init__.py` and `web/package.json` carry the same
  `X.Y.Z` (`web/package.json` is `private` — internal, never published).
- Release flow: bump versions + changelog, tag `vX.Y.Z`; the release
  workflow re-validates everything and builds artifacts. Publishing a
  GitHub Release requires the owner to set `RELEASE_PUBLISH=true`;
  nothing publishes automatically.
- Never commit cookies, tokens, real personal post data, or
  machine-specific paths; sanitize new fixtures.
- See `docs/architecture/overview.md` for where code belongs,
  `docs/security/index.md` for the trust boundaries,
  `docs/release/index.md` for the tag → validate → opt-in publish
  flow, and `docs/architecture/deployment.md` for the three
  independently deployable edges.

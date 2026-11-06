# Contributing to Maages

## Development setup

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python main.py --help
```

The web UI lives in `web/` (Vite + React + TypeScript):

```bash
cd web
npm ci
npm run dev          # UI on the Vite port, API on 127.0.0.1:8765
npm run build        # production bundle into web/dist (served by --server)
```

## Running the checks

Everything offline and deterministic:

```bash
python -m pytest tests/ -q          # parser/netguard/paths/limits/API tests
node web/scripts/test-worker.mjs    # Cloudflare Worker validation tests
node web/scripts/validate.mjs       # URL-shape validator parity checks
```

`python main.py --server` starts the FastAPI app (default
127.0.0.1:8765) and serves `web/dist` when built. The e2e script
(`npm run test:e2e` in `web/`) drives a real browser against a running
local server and needs Playwright; it is not part of the offline suite.

## Conventions

- Conventional commits (`feat(scope):`, `fix(security):`, `chore:`);
  user-visible changes get a `CHANGELOG.md` entry and a version bump in
  `pyproject.toml`, `src/meta_images/__init__.py` and `web/package.json`.
  All three declare the same `X.Y.Z`; `web/package.json` is an internal
  (`"private": true`) package — its version tracks the app release and is
  never published independently. The release workflow validates this
  consistency before anything is tagged.
- Never commit personal post URLs, cookies, tokens, downloaded media or
  `reports/` scratch files — they belong to the gitignore list.
- Keep the Python import package `meta_images` and the distribution
  name `meta-images` as they are; renaming is a separate migration.
- New resource bounds belong in `src/meta_images/config.py`,
  network trust checks in `src/meta_images/infrastructure/http/netguard.py`.

## Reporting bugs

Plain issues are fine for non-security bugs. For anything matching
`SECURITY.md`, use private vulnerability reporting instead.

# Changelog

This project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]
### Changed
- **Packaging:** `fastapi`/`uvicorn` moved from hard dependencies to the
  optional `[server]` extra — CLI-only installs need only `curl_cffi`
  (the server stack was already imported lazily). From a checkout the
  quick-start (`pip install -r requirements.txt`) still covers both;
  `--server` without the extra now exits with an install hint instead
  of serving nothing. See ADR-0005.
### Added
- **CI/release gates:** dependency vulnerability audits — `pip-audit`
  over the runtime requirements and `npm audit --audit-level=high`
  over the frontend lockfile (both verified clean locally).
- **Pinterest upstream flakiness fix (owner-approved):** the shared
  page-fetch transport now uses the same typed retry policy as image
  downloads — transient 429/5xx and connection errors back off
  (exponential + jitter, `Retry-After` honored, capped at 30s),
  permanent statuses fail fast, tiny shell-page bodies stay bounded.
  Six deterministic transport tests added (suite now 183).
### Internal
- Source tree, tests, frontend and docs re-laid to the documented
  target architecture (`domain/ application/ infrastructure/
  interfaces/`; `tests/{unit,integration,contract}`;
  `web/src/{app,features,services,components,types,lib}`;
  `docs/{security,release,architecture/adr}`) — behavior-preserving,
  no import-namespace or API changes.

## [0.8.0] - 2026-11-05
### Added
- **Pinterest platform support** — anonymous extraction of every image from
  public pins: `pinterest.<tld>/pin/<id>/` links (incl. `id.pinterest.com`
  and ccTLD variants) and `pin.it/…` short links. Carousel pins expose all
  slots at true original resolution via `i.pinimg.com/originals/…` derived
  from each image signature; single-image and video-cover pins fall back to
  `images_orig` / `og:image`.
- New `meta_images.core.pinterest` extractor (Relay-JSON based, parse +
  pure `parse_html` split), platform detection/URL validation, CLI
  `--source pinterest`, API CDN allowlist (`pinimg.com`) and referer wiring.
- Web UI: Pinterest in the source filter, progress platform row and result
  cards (`SiPinterest` badge); relay-mode JS port of the parser and
  extended worker host allowlist for personal relays.
- Resilience: Pinterest page fetches retry up to 3 times, switching to the
  direct `/pin/<id>/` URL when a short link lands on a client-rendered
  shell page without embedded data (observed intermittently ~25% of
  consecutive hits).
- e2e batch now includes a real 5-image Pinterest carousel; offline pytest
  covers the extractor against a saved fixture plus the fallback path.

### Fixed
- Python package version (`0.6.0`) re-synced with the web release line.

## [0.7.0] - 2026-11-05
### Added
- **Four result display styles** — single-image **Carousel** (default,
  framed viewport with arrows, counter chip and dots), **Compact** list,
  vertical **List** playlist with per-image metadata, and the classic
  thumbnail **Grid** (unchanged design). A switcher button next to
  History cycles the styles; the choice persists across reloads
  (`mi.viewStyle`), switching never re-fetches or resets results.
- **Image lightbox** — full-size viewer with prev/next buttons, keyboard
  navigation (←/→/Esc) and a per-image download action, available from
  the Carousel, List and Compact layouts.
- e2e asserts the switcher cycle, zero extra `/api/parse` requests while
  switching, lightbox behavior and persistence after reload.

## [0.6.0] - 2026-11-05
### Added
- **Fetch progress section** (Concept B) inside the main card: overall
  percent bar with green ok / red failed / striped in-flight segments,
  ok/failed/image/throughput chips, elapsed + live ETA, per-platform
  progress bars with brand icons, and a "processing <platform> · <url>"
  line for the current post.
- Fetch now parses **one URL per request** so progress reflects real
  per-URL completion instead of a single blind round-trip.
- e2e asserts the completed state ("Finished N URLs") and that
  elapsed/ETA timers are gone once processing ends.

### Changed
- History trigger moved inside the main card bottom row (validity left,
  History right).

## [0.5.0] - 2026-11-04
### Added
- **Rebrand to Maages** — card wordmark in Space Grotesk, page title, SEO
  metadata and API strings; `meta-images` remains as the pip package name.
- **URL History** — every fetched/packed URL is stored in localStorage with
  date & time; scrollable modal with total count, one-click copy, clear and
  CSV export (`maages_download_history_<timestamp>.csv`).
- **SEO / Open Graph** — description, keywords, `og:*` tags, Twitter
  `summary_large_image` card and a generated `og-image.png` (1200x630).
- Web UI migrated from JSX/CommonJS to **TypeScript/TSX** (`tsconfig.json`,
  typed engine/parsers, `vite.config.ts`); `npx tsc --noEmit` is part of the
  build checks.
- E2E now covers the Samsung Galaxy A55 viewport (360x800) and asserts ZIP
  naming and non-trivial sizes for both batch and per-post archives.

### Changed
- Connection status, settings and theme toggle moved into the main card's
  top-right corner; the page header is gone. Status is now a small colored
  dot (green connected / amber relay / red offline / gray probing).
- Mobile: source buttons (Auto/Facebook/Threads/Instagram) are icon-only in
  one row (Auto uses a zap icon); Fetch/ZIP buttons compacted.
- Full captions are shown by default (no click-to-expand).
- ZIP filenames: single post → `<author>_<post_id>_<count>.zip`, batch →
  `maages_batch_<N>posts_<M>images.zip`; images inside every archive are
  `<idImage>_<index>.<ext>` on all platforms.
- Footer: `Maages · v0.5.0 · © <year> made by motebaya` with GitHub icon;
  "MIT licensed" text removed.
- URL textarea scrollbar hidden; small clear (✕) button added.

### Fixed
- **ZIP produced a 0 KB `meta-images.zip`**: `api/app.py` used `re.sub`
  without `import re`, so `/api/zip` and `/api/image` crashed with
  `NameError` after packaging. Verified fixed: 11.4 MB batch and 4.2 MB
  per-post downloads in e2e.
- Threads share URLs containing `-`/`_` (e.g. `share/HG-Q_AiVM`) were
  wrongly rejected; charset extended in both validators.
- Threads images downloaded as `image._jpg` — `/api/image` now takes a
  `name` param and appends the real extension from `Content-Type`.
- Threads image ids were CDN path junk (`t51.82787-15…`); now the numeric
  `pk` (or `code`) from the payload, matching CLI output.
- Threads avatars missing: the payload key is `profile_pic_url`, not
  `profile_image_url`.
- Facebook captions truncated with `…`: `og:description` is cut
  server-side by Facebook; the full text is now read from
  `story.message.text` (both Python and TS parsers).

## [0.4.0] - 2026-11-04
### Added
- URL shape validation (`core/validation.py` + JS mirror): invalid post
  links are rejected client-side and server-side before any HTTP request;
  the UI shows rejected URLs inline instead of wasting a result card.
- Playwright e2e script (`web/scripts/e2e.mjs`): desktop + mobile browser
  run against the live server — validation chips, light/dark screenshots
  into `reports/shots/`, and a real batch-ZIP download check.

### Fixed
- Mobile UX from screenshot review: oversized stacked buttons removed —
  per-post ZIP is now a compact header icon button; thumbnails use a
  3:4 portrait grid; action buttons scale down on small screens; status
  chip shortened; lazy-loaded images verified in-browser.

## [0.3.0] - 2026-11-03
### Added
- **Threads and Instagram support**: full carousel extraction with original
  resolutions plus metadata (caption, likes, comments, shares, avatar).
  Instagram reads the embedded `<script type="application/json">` media
  object; age-gated posts still only expose the first image.
- Shared extraction core at `src/meta_images/core/` (facebook/threads/
  instagram modules, platform detection and dispatch).
- **FastAPI backend** (`meta_images.api`): `/api/health`, `/api/parse`,
  `/api/zip`, `/api/image` (CDN-byte relay with host allowlist) plus static
  serving of the built web UI.
- `python main.py --server` starts the API and the web UI in one process
  (same-origin: no CORS), defaults to `http://127.0.0.1:8765`.
- CLI `-s/--source facebook|threads|instagram` to force a platform.
- Output layout is now `downloads/<platform>/<author>/<post_id>/…`.
- Web UI redesign: neumorphic theme with dark/light toggle, react-icons,
  Inter variable font, favicon, motebaya footer, responsive grid, metadata
  cards (avatar, caption, likes/comments/shares) and per-image downloads.
- Web engine auto-detects the local server, falls back to a user-provided
  personal relay, and explains the CORS reality when neither is available.

### Changed
- Project renamed `fbimages-cli` → `meta-images` (pip package `meta-images`,
  console script `meta-images`).
- Removed bundled public CORS proxies (unreliable and privacy-leaking);
  server mode or a self-hosted relay are the supported paths.

### Removed
- Bundled `urls.txt` sample; URL list files are now user-supplied and
  git-ignored (personal URL lists stay local).

## [0.2.0] - 2026-11-02
### Changed
- Moved package to `src/fbimages/`; entry point is now `python main.py`.
- Post folders are named by numeric `story_fbid` (e.g. `122180468162651336`)
  instead of the opaque `pfbid...` string.
### Added
- Byte-level deduplication (md5) within a post: identical images are
  removed and recorded as `duplicate_of` in the manifest.

## [0.1.0] - 2026-11-02
### Added
- Anonymous extraction of all carousel images from public Facebook
  multi-image posts via the `media/set?set=pcb.<story_fbid>` page
  (the post page itself only server-renders the first 5 images).
- CLI (`fbimages`) accepting post URLs, `/share/p/...` short links and
  URL list files.
- Output layout `downloads/<author>/<post_id>/<photo_id>_<index>.<ext>`.
- Per-post `_manifest.json` with source URLs, sizes and dimensions.
- Async parallel downloads (`--workers`), retries with per-image
  backoff, skip-existing resume, `--dry-run`.

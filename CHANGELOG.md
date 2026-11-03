# Changelog

This project follows [Semantic Versioning](https://semver.org/).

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

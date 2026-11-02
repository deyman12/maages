# Changelog

This project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]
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

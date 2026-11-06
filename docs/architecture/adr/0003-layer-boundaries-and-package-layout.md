# ADR-0003: Domain/application boundaries and the §2 package layout

Date: 2026-11-06 · Status: accepted

## Context
task.md §2 defines a target layout (`domain/ application/
infrastructure/ interfaces/ config.py`) as a directional goal while
warning against moves that only match the diagram. Phase 2 established
the layer *responsibilities* first (services shared by CLI/API, pure
models, extractor contract, parity corpus); the owner then directed
that the layout itself be realized.

## Decision
`src/meta_images/` now physically follows §2 (commit 4476b56). Each
move maps an existing, tested responsibility:
- `detect_platform` joined `validate_url` in the domain, eliminating
  the old validation↔registry lazy-import cycle.
- The duplicated fetch loops in downloader became
  `infrastructure/http/fetch.py` (one validated boundary).
- `storage.py` split into `paths` + `manifest`; zipfile mechanics
  extracted into `infrastructure/archives/zip_writer.py` so caps stay
  an application decision.
- Named domain exceptions subclass the historical
  ValueError/RuntimeError, so the public failure contract is unchanged
  (catch sites keep working).

Pragmatic deviation from strict clean architecture: application
services import infrastructure modules concretely. There is exactly
one implementation per boundary today; interfaces + DI would be
speculative abstraction (§1 rule 9). Revisit if a second transport or
storage backend is ever added.

## Consequences
- Import-direction violations are now visible from the tree alone;
  the domain imports only stdlib.
- mypy strict scope grew with the move (8 files) — see pyproject
  comments for remaining documented exclusions.

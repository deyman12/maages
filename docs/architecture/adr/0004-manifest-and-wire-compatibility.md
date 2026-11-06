# ADR-0004: Manifest and API wire compatibility are versioned, not mutated

Date: 2026-11-06 · Status: accepted

## Context
`_manifest.json` on disk and the `/api/parse` post shape are consumed
outside this repo (user scripts, the frontend). P1.4 needed richer
counts (discovered/downloaded/stored/skipped/duplicates/failed).

## Decision
- Manifest carries `manifest_version` (currently 2). Changes are
  additive + versioned; `image_count` means retained files, the
  `counts{}` object breaks down the pipeline, and superseded
  duplicates stay in `images` with `duplicate_of` + `present: false`
  rather than being silently dropped.
- The wire post shape (`Post.to_dict()`, camelCase) is a contract
  pinned by `tests/contract/test_api_contract.py` plus the parity
  corpus; the layout refactor deliberately produced zero changes to
  either.
- `_metadata.json` inside ZIPs is the same dict minus `images`.

## Consequences
- Consumers can branch on `manifest_version`; old manifests stay
  readable. Any future breaking shape change requires a new version
  field value and a migration note in CHANGELOG before release.

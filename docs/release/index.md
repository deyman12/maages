# Release process

Releases are tag-driven and publish nothing automatically. This mirrors
`.github/workflows/release.yml` exactly (P3.5); read the workflow for
ground truth.

## Version policy

SemVer. Three manifests must carry the identical `X.Y.Z`:

- `pyproject.toml` (distribution `meta-images`)
- `src/meta_images/__init__.py` (`__version__`)
- `web/package.json` (`private: true` — internal only, never published
  independently)

History lives in `CHANGELOG.md` with one section per release.

## Preparing a release (local, manual)

1. Update `CHANGELOG.md` with the release section.
2. Bump the three version manifests to the same `X.Y.Z`.
3. Run every gate locally (`docs/development/index.md` table) plus the
   live e2e (`node web/scripts/e2e.mjs`) against a fresh
   `python main.py --server`.
4. Commit; then create the tag `vX.Y.Z` locally.

Pushing the tag or publishing is an owner decision — never performed
by automated agents in this project.

## What the release workflow does on `v*`

1. **Tag validation** — format must be `vX.Y.Z`; each of the three
   manifests is checked against the tag version; any mismatch fails
   the run.
2. **Full gate re-run** — the same Python (ruff check/format, mypy,
   compileall, pytest, build) and frontend (typecheck, build,
   parity/zip/worker) commands as PR CI.
3. **Artifacts** — wheel + sdist + web `dist/` are uploaded as
   `release-candidates`. This is the default outcome: validated
   artifacts, no public release.

## Opt-in publishing

A GitHub Release is created **only** when the repository variable
`RELEASE_PUBLISH` (Variables tab, not Secrets) is set to `true` —
the publish job is guarded by
`if: github.ref_type == 'tag' && vars.RELEASE_PUBLISH == 'true'`.
Release notes are generated from the matching `CHANGELOG.md` section.
PyPI publishing is not wired at all.

## Rollback stance

Tags are never deleted or moved (no history rewrites). To abandon a
bad tag, cut a higher version instead.

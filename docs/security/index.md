# Security boundaries

This document pins down where trust is decided in the current
`src/meta_images/` layout (post-§2 restructure, commit 4476b56). Every
boundary below has a matching offline test group; the response policy
for each class of bug lives in the root `SECURITY.md`.

## Untrusted inputs

Everything that reaches the program from outside is attacker-shaped
data: user-supplied post URLs (CLI args, `/api/parse`, `/api/zip`),
third-party HTML/JSON from Meta and Pinterest, CDN URLs handed to
`/api/image`, and ZIP entry names derived from parsed content.

## URL shape validation — `domain/contracts/url_validation.py`

`validate_url` rejects malformed URLs before any network request:
length and control-character caps, per-platform shape patterns, and
forced-platform mismatch (`Not a valid facebook …`). Failures raise
`ValidationError` (a `ValueError` subclass — the historical convention).
The same corpus is mirrored in TypeScript
(`web/src/services/validate.ts`); `tests/fixtures/url_cases.json` keeps
both sides honest (52 cases, run by pytest and node alike).

## Network trust — `infrastructure/http/netguard.py`

`/api/image` and the Worker relay fetch only after `validate_image_url`
passes: HTTPS-only, exact DNS-suffix match against the CDN host
allowlist, rejection of IP-literal and private/link-local/loopback
targets, and re-validation of every manual redirect hop. Fetches go
through `fetch_image` with a hard byte cap and an `image/*` content-type
gate. Do not weaken the allowlist to make a test pass.

Known accepted risk: DNS-rebinding TOCTOU between resolution and
connect (documented in the final audit); closing it needs
connection-level IP pinning.

## Transport resilience — `infrastructure/http/retries.py`, `config.py`

Typed `FetchFailure` kinds separate transient from permanent errors;
backoff with jitter, `Retry-After` honored within a bound. All resource
bounds live in `config.py` (`MAAGES_MAX_*` env-tunable with floors):
bytes, entries, redirects, images per post, batch size, workers, timeout.

## Filesystem safety — `infrastructure/storage/`

`paths.py` sanitizes slugs and filenames, enforces output-directory
containment (`resolve_within`) and stable `<id>_<index>` naming;
`manifest.py` serializes schema-v2 manifests with counts and `present`
flags. Parser-produced identifiers can never escape the output root or
choose traversal names.

## Archives — `application/services/archive.py` + `infrastructure/archives/`

The application service owns policy (entry/image/byte caps, metadata
embed, guaranteed temp-file cleanup); `ZipArchive` in
`infrastructure/archives/zip_writer.py` is pure tempfile + zipfile
mechanics. A cap abort closes and unlinks the temp file, so a failed
build leaves no orphan.

## API surface — `interfaces/http/`

`routes/endpoints.py` maps failures to controlled codes and never
leaks internal exception text: `error_text` collapses anything but
`ValueError` to a generic client message. Request contracts live in
`application/dto/` and Pydantic schemas in `interfaces/http/schemas.py`.
CORS origins are env-configurable (`MAAGES_CORS_ORIGINS`); the default
`*` is deliberate for the static Pages UI, with credentials never
enabled. The server binds `127.0.0.1` by default.

## Worker relay — `web/worker/`

The Cloudflare Worker is a separate trust zone with its own hostname
allowlist (validated, not obscured) and its own test suite
(`npm run test:worker`, 35 deterministic checks). Its deployment URL
may become public — treat the allowlist as the real boundary.

## Secrets policy

No cookies, tokens, credentials, private post URLs or personal
datasets in tracked files, CI logs, or reports. `urls.txt` and
`reports/` stay gitignored. Error strings shown to clients are
generic; internal messages never cross the API boundary verbatim.

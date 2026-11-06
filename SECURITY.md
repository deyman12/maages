# Security Policy

Maages is an anonymous image extractor that deliberately fetches
untrusted input from the public internet: user-supplied post URLs,
third-party HTML, CDN URLs handed to `/api/image` and the Cloudflare
Worker relay, and archives assembled from all of that. Treat any way to
make those paths fetch, write, or leak something they should not as a
security bug. Where each boundary lives in the current layout is
documented in [`docs/security/index.md`](docs/security/index.md).

## Supported versions

The project is pre-1.0. Security fixes land on `main` and ship in the
next tagged release; older tags are not backported.

## What counts as a vulnerability

- SSRF or DNS-rebinding around `/api/image` (`src/meta_images/infrastructure/http/netguard.py`)
  or the Worker relay — e.g. reaching loopback, link-local (169.254.*),
  private ranges, or non-allowlisted hosts.
- Path traversal in filesystem output or ZIP entry names
  (`infrastructure/storage/`, `application/services/downloading.py`,
  `interfaces/http/`).
- Resource exhaustion: unbounded bytes, entries, redirects, or
  concurrency despite `config.py`.
- Parser-triggered writes of attacker-chosen identifiers
  (image ids, slugs, metadata fields).
- Anything that turns the Worker's host allowlist into assumed
  authentication — see below.

## What is not a vulnerability

- The Worker and `/api/*` CORS are convenience plumbing (`*` origins).
  The Worker's real boundary is its hostname validation, not obscurity;
  assume the deployment URL can become public.
- Content obtained from posts that are public by design.
- Upstream platform anti-bot behaviour (shell pages, rate limits).

## Reporting

Use **GitHub private vulnerability reporting** for this repository
(Security → Advisories → Report a vulnerability). Please do not open a
public issue for a live vulnerability. Include the endpoint or module,
a reproducing request/URL shape, and the observed effect. No secret
values, real cookies, or private post links in the report.

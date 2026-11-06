# ADR-0001: Python API and Cloudflare Worker keep separate responsibilities

Date: 2026-11-06 · Status: accepted

## Context
Two backends exist: the Python FastAPI app (`interfaces/http`) which
parses posts, proxies CDN images with SSRF validation and builds batch
ZIPs, and a Cloudflare Worker (`web/worker/`) which only relays a
single image URL when the browser cannot fetch it directly (relay mode).

## Decision
The Worker remains a stateless image relay — it never becomes the
primary extraction backend and the Python API never depends on it.
Both are deployed independently; the frontend can use, combine or skip
them (see ADR-0002). Each enforces its own host allowlist
(`infrastructure/http/netguard.py` vs `validateTarget` in the Worker) —
intentional duplication at a security boundary, since they run in
different trust environments.

## Consequences
- Feature work on extraction happens only in Python; the Worker changes
  only when relay semantics change, and its 35 deterministic checks
  (`npm run test:worker`) gate that.
- Two allowlists must be kept consistent by review; no shared code is
  possible across the runtime boundary.

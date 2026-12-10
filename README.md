# Maages

> formerly `meta-images` — same engine, new name

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Platforms 4](https://img.shields.io/badge/platforms-Facebook%20%C2%B7%20Threads%20%C2%B7%20Instagram%20%C2%B7%20Pinterest-lightgrey)](#how-it-works)
[![TLS impersonation curl_cffi](https://img.shields.io/badge/TLS--impersonation-curl__cffi-orange)](https://github.com/yifeikong/curl_cffi)

Download **all** images from public Facebook, Threads, Instagram and Pinterest posts —
anonymously, no login, no cookies. CLI **and** a local web UI with ZIP export.

## Features

- **Four platforms** — Facebook, Threads, Instagram and Pinterest carousels, fully
  parsed from server-rendered data (no API keys, no session)
- **Complete carousels** — Facebook `media/set` quirk gets every image (the
  post page only server-renders the first 5); Threads/Instagram expose
  original-resolution JSON right on the page
- **Fully anonymous** — Chrome TLS impersonation via `curl_cffi`
- **Web UI** — `python main.py --server` starts the API *and* serves the
  React + TypeScript app; open `http://127.0.0.1:8765`, paste URLs, preview
  full captions and metadata, download one ZIP
- **Fetch progress** — a live section inside the main card while fetching:
  overall percent bar (ok / failed / in-flight segments), elapsed + ETA,
  per-platform progress with brand icons, image and throughput counters,
  and the post currently being processed; timers freeze in a clear
  completed state at 100%
- **Result display styles** — four switchable layouts for the image
  previews: single-image **Carousel** (default), **Compact** list,
  vertical **List** playlist and the classic thumbnail **Grid**. One
  button next to History cycles the styles; the choice is remembered
  across reloads, switching never re-fetches or resets results, and
  opening any preview shows a full-size lightbox with keyboard navigation
- **URL history** — every fetched/packed URL is stored in your browser
  (localStorage) with date & time; scrollable modal with one-click copy,
  total count and CSV export (`maages_download_history_<timestamp>.csv`)
- **ZIP naming** — per-post archives are `<author>_<post_id>_<count>.zip`,
  batch archives `maages_batch_<N>posts_<M>images.zip`; images inside are
  always `<idImage>_<index>.<ext>` on all platforms
- **Organized output** — `downloads/<platform>/<author>/<post_id>/…`
  (`-o/--output DIR` or `MAAGES_OUTPUT_DIR` override the default; an
  installed package never writes inside site-packages)
- **Parallel + resume-safe + deduplicated** — asyncio downloads, skip
  existing files, byte-identical images (md5) collapsed
- **Batch mode** — many URLs from arguments or `.txt` files
- **URL validation** — malformed links (e.g. `threads.com/adbadbasdsa`) are
  rejected client-side *and* server-side before any HTTP request is spent
- **Metadata** — caption, likes, comments/shares and per-post manifests

## Quick start

```bash
git clone <this-repo>
cd <checkout-directory>
pip install -r requirements.txt

python main.py https://web.facebook.com/share/p/1J4E7insiY/   # CLI download
python main.py --server                                       # web UI
```

Then open **http://127.0.0.1:8765** — the backend and the UI are served from
one process, same-origin, so CORS never gets involved.

CLI-only? `pip install curl_cffi` is all the extractor needs; `fastapi` and
`uvicorn` are optional (`pip install ".[server]"` / the `meta-images[server]`
extra) and only imported when `--server` runs.

## CLI usage

```bash
python main.py <url> [...]                # one or more post URLs / .txt files
python main.py -f my_urls.txt -w 8        # explicit file, 8 parallel downloads
python main.py -s threads urls.txt        # force platform (skip URL sniffing)
python main.py -n <url>                   # dry run: list images only
python main.py --help
```

| Option | Description |
|--------|-------------|
| `-s, --source` | `facebook` \| `threads` \| `instagram` \| `pinterest` (default: detect from URL) |
| `-f, --file PATH` | URL list file (repeatable) |
| `-w, --workers N` | parallel image downloads per post (default 4) |
| `-n, --dry-run` | discover and list images without downloading |
| `--server` | start the web UI + API server |
| `--host` / `--port` | server bind address (default `127.0.0.1:8765`) |
| `-v, --verbose` | debug logging |

Exit codes: `0` all images saved · `1` partial/total failure · `2` bad input.

## Output

```
downloads/
└── facebook/
    └── mangakakalot.official/
        └── 122180468162651336/
            ├── _manifest.json
            ├── 122180467790651336_01.jpg
            └── ...
```

File extensions come from the response `Content-Type`, not the CDN URL —
Meta's `.png` paths frequently serve JPEG data.

## Web app

Under `web/`: React + TypeScript (Vite) + Tailwind, neumorphic light/dark
theme, built to pure static files with SEO/Open Graph metadata and an
`og-image.png` banner.

```bash
cd web && npm install && npm run dev     # develop against a local API
npm run build                            # dist/ (also served by --server)
```

Two ways to use the deployed static UI (GitHub Pages):

1. **Local server mode (recommended)** — run `python main.py --server` and
   the page auto-connects to `http://127.0.0.1:8765` (CORS is open on the
   API endpoints). Full parsing, per-image downloads and ZIP.
2. **Personal relay mode** — deploy the tiny Cloudflare Worker in
   `web/worker/` (free, one click from the app's settings), paste its URL
   into the guided setup there. The parsing then runs in your browser
   with the same extractors ported to JS.

**Why no "just fetch from Facebook directly"?** Browsers refuse to read any
cross-origin response body unless the site sends `Access-Control-Allow-Origin`
— Meta doesn't, and no 2026 trick changes that. Displaying a known image URL
in an `<img>` tag works cross-origin; *reading* the post HTML does not. That's
why the local server exists, and why shared public CORS proxies are not built
in — they're unreliable and your URLs aren't private when they relay them.

### Deploying a personal relay

Only needed if you want the static GitHub Pages UI to work *without* running
`python main.py --server` on the machine you browse from. A relay is any
endpoint **you control** that can (1) fetch `facebook.com` / `threads.com` /
`instagram.com` / `pinterest.com` pages and (2) add `Access-Control-Allow-Origin` to its
responses — all parsing then happens in your browser with the same extractors
ported to TS. In the app's settings, the guided setup asks for the endpoint's
plain URL and builds the `?url={url}` template for you (a hand-written
template is still accepted as-is), then tests the relay before saving it.

**Cloudflare Workers (recommended: free plan, no card, edge-deployed):**

[![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https://github.com/motebaya/maages/tree/main/web/worker)

One click: the button clones this repo into your GitHub account, reads the
committed `web/worker/wrangler.toml`, and deploys the worker as
`maages-relay.<your-subdomain>.workers.dev`. Then open the app's gear →
*Personal relay* and paste that URL into the guided setup.

Prefer the terminal? The same committed config drives wrangler directly —
no config file to write:

```bash
npm i -g wrangler
wrangler login
cd web/worker
npx wrangler deploy
# → https://maages-relay.<your-subdomain>.workers.dev
```

**Cloudflare is not the only option** — anything meeting the two requirements
above works:

| Host | Notes |
|------|-------|
| Vercel / Netlify Functions | one small serverless function: fetch + return with `access-control-allow-origin: *` |
| Deno Deploy | the example worker runs nearly verbatim (same Fetch/`Response` API) |
| VPS / home server / nginx | `proxy_pass` + `add_header Access-Control-Allow-Origin`; or run `python main.py --server` on a home box and point the Pages UI at its `/api` |
| Bun / Node on any box | ~20-line script mirroring `web/worker/meta-images-proxy.worker.js` |

Two rules for any relay you deploy:

- **Keep the Meta-host allowlist** (the example worker has one) — without it
  your endpoint is an open proxy that others can abuse.
- The relay sees every URL you paste; that's exactly why Maages only ever
  suggests relays *you* own and refuses to bundle public CORS proxies.

| Platform | Support |
|----------|---------|
| Facebook  | ✅ all carousel images at max viewer resolution |
| Threads   | ✅ all images incl. **original resolution**, caption, likes, quotes |
| Instagram | ✅ full carousel + metadata on non-age-gated posts (age-gated posts only expose the first image anonymously) |
| Pinterest | ✅ all carousel images at **original resolution** via `/pin/<id>/` or `pin.it` short links (board/profile listings not supported) |

## Server API reference

With `python main.py --server` running, the same functionality the CLI
exposes is available over HTTP (all requests are same-origin JSON):

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/health` | GET | liveness + version probe (the UI uses this to auto-connect) |
| `/api/parse` | POST | parse URLs, return image URIs + metadata as JSON |
| `/api/image?url=&platform=&name=` | GET | relay raw bytes from Meta CDN hosts (host-allowlisted); `name` controls the downloaded filename (`<id>_<index>`) |
| `/api/zip` | POST | fetch every image of every URL and stream one ZIP, named via `Content-Disposition` |
| `/` | GET | the built web UI (`web/dist`, if present) |

```bash
# parse
curl -X POST http://127.0.0.1:8765/api/parse \
  -H "Content-Type: application/json" \
  -d '{"urls": ["https://www.threads.com/share/IacmJJkA6"], "source": null}'

# zip (prints the archive to a file)
curl -X POST http://127.0.0.1:8765/api/zip \
  -H "Content-Type: application/json" \
  -d '{"urls": ["https://www.instagram.com/p/DfLvOH7FD12/"]}' -o posts.zip
```

`/api/parse` returns, per post: `platform`, `author`, `postId`, `caption`,
`avatarUrl`, `likes`, `comments`, `shares`, `warning` and `images[]`
(`id`, `index`, `width`, `height`, `uri`). `source` may force
`"facebook" | "threads" | "instagram" | "pinterest"`; `null` auto-detects from the URL.
The ZIP uses the CLI's folder layout (`<platform>/<author>/<post_id>/…`),
names images `<idImage>_<index>.<ext>` consistently across platforms and
includes a `_metadata.json` per post. The archive filename follows the same
convention as the UI buttons: single post → `<author>_<post_id>_<count>.zip`,
batch → `maages_batch_<N>posts_<M>images.zip`.

The API binds to `127.0.0.1` by default and only proxies image URLs on
Meta's own CDN hosts, so it cannot be turned into an open proxy. If you
start it with `--host 0.0.0.0`, be aware you are exposing it to your whole
network.

## How it works

1. Resolve the (short) URL with `curl_cffi` Chrome impersonation.
2. **Facebook**: extract `story_fbid` from embedded JSON, fetch
   `media/set?set=pcb.<story_fbid>` which embeds *every* image URI.
   **Threads**: locate the thread JSON around the `"code":"<id>"` anchor and
   walk `carousel_media[].image_versions2.candidates`.
   **Instagram**: parse the `<script type="application/json">` block
   embedding the full media object (`carousel_media`, caption, counts);
   the first candidate of each item is the original-resolution file.
   **Pinterest**: parse the pin object out of the
   `<script data-relay-completed-request>` payload; every carousel slot is a
   32-hex signature, and `i.pinimg.com/originals/<x1>/<x2>/<x3>/<sig>.jpg`
   gives the true original (short links and shell pages re-fetched once).
3. Download URIs verbatim and in parallel — CDN links are signed; rewriting
   their parameters returns a rejection stub.

## Project layout

```
main.py                       entry point (CLI + --server)
src/meta_images/              layered per docs/architecture/overview.md
├── domain/                   pure core: enums, exceptions, models/ (Post,
│                             ImageRef), contracts/ (URL shape rules —
│                             mirrored in TS — + Extractor protocol)
├── application/              use-cases shared by CLI + web API:
│   ├── services/             extraction, archive, downloading
│   └── dto/                  wire shapes (camelCase)
├── infrastructure/           http/ (session, netguard SSRF, retries,
│                             fetch), extractors/platforms/ (facebook,
│                             threads, instagram, pinterest + registry),
│                             storage/ (paths, manifest), archives/ (zip)
├── interfaces/               cli/ (argparse + terminal) and http/
│                             (FastAPI app, /api/parse, /api/zip,
│                             /api/image, /api/health, schemas, routes)
└── config.py                 env-tunable resource bounds + app config
web/                          React SPA (Vite + Tailwind) — app/,
                              features/, components/, services/, lib/
tests/                        unit/ · integration/ · contract/ · fixtures/
```

## Development

```bash
pip install -r requirements-dev.txt
ruff check src tests main.py && ruff format --check src tests main.py
mypy                                           # strict on the typed modules
python -m pytest tests -q                      # offline, deterministic
npm --prefix web ci && npm --prefix web run typecheck
npm --prefix web run test:parity               # shared URL contract corpus
npm --prefix web run test:zip                  # ZIP builder checks
npm --prefix web run test:worker               # relay worker checks
node --experimental-strip-types web/scripts/validate.mjs reports/fixtures  # JS parser fixtures
node web/scripts/e2e.mjs                       # real-browser UI test (live platforms)
```

Layer boundaries: `docs/architecture/overview.md` · deployment: `docs/architecture/deployment.md` · dev workflow: `docs/development/index.md`

The e2e script (Playwright) drives the served UI in Chromium at three
viewports — desktop 1280x900, mobile 390x844 and Samsung Galaxy A55
360x800: pastes a mixed batch (Threads + Instagram + Facebook + Pinterest + a
hyphen/underscore share id + one deliberately invalid URL), asserts the
invalid one is rejected inline, screenshots light/dark results into
`reports/shots/`, and downloads the batch and per-post ZIPs asserting both
naming scheme and non-trivial size. Run it after `python main.py --server`.

### Accepted URL shapes

| Platform | Valid examples | Rejected |
|----------|----------------|----------|
| Facebook | `facebook.com/share/p/<id>/`, `facebook.com/<user>/posts/pfbid…`, `photo.php?fbid=…`, `story.php?story_fbid=…`, `media/set/?set=pcb.…`, `fb.me/…` | profile pages, bare domain |
| Threads  | `threads.com/share/<id>`, `threads.com/@user/post/<code>` | `threads.com/adbadbasdsa` |
| Instagram| `instagram.com/p/<code>/`, `instagram.com/reel(s)/<code>/` | profile pages |
| Pinterest| `pinterest.<tld>/pin/<id>/` (any ccTLD/subdomain), `pin.it/<code>` | profile/board pages, bare domain |

Validation lives in `src/meta_images/domain/contracts/url_validation.py`
and its TS mirror `web/src/services/validate.ts` — keep both in sync
(`tests/fixtures/url_cases.json` is the shared contract corpus).

## Versioning

Released under [Semantic Versioning](https://semver.org/); history in
[CHANGELOG.md](CHANGELOG.md).

## License

Released under the [MIT License](LICENSE).

## Author

**motebaya**

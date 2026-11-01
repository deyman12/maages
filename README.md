# fbimages-cli

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Dependencies 1](https://img.shields.io/badge/dependencies-1-lightgrey)](pyproject.toml)
[![TLS impersonation curl_cffi](https://img.shields.io/badge/TLS--impersonation-curl__cffi-orange)](https://github.com/yifeikong/curl_cffi)

Download **all** images from public Facebook multi-image posts — anonymously,
no login, no cookies, one command.

## Features

- **Complete carousel** — gets every image, not just the first 5 Facebook
  server-renders on the post page
- **Fully anonymous** — no account, no cookies, no API keys; Chrome TLS
  impersonation via `curl_cffi`
- **Organized output** — `downloads/<author>/<story_fbid>/<photo_id>_<index>.jpg`
- **Parallel downloads** — asyncio, configurable worker count
- **Resume-safe** — re-running skips files already on disk; partial failures
  self-heal
- **Deduplicated** — byte-identical images (md5) are dropped within a post
- **Batch mode** — many URLs at once from `urls.txt`
- **Auditable** — a `_manifest.json` per post with dimensions, sizes and the
  exact CDN URI of every image

## Quick start

```bash
git clone <this-repo> && cd fbimages-cli
python main.py https://web.facebook.com/share/p/1J4E7insiY/
```

No installation required — the only runtime dependency is `curl_cffi`:

```bash
pip install -r requirements.txt
```

Optionally install as a command (`fbimages ...`):

```bash
pip install -e .
```

## Usage

```bash
python main.py <url> [...]             # one or more post URLs
python main.py urls.txt                # .txt file as positional argument
python main.py -f urls.txt -w 8        # explicit file, 8 parallel downloads
python main.py -n <url>                # dry run: list images, don't download
python main.py -v <url>                # debug logging
python main.py --help
```

Both `/share/p/...` short links and full post URLs are accepted. In URL
files, blank lines and `#` comments are ignored; duplicate URLs are dropped.

| Option | Description |
|--------|-------------|
| `-f, --file PATH` | URL list file (repeatable) |
| `-w, --workers N` | parallel image downloads per post (default 4) |
| `-n, --dry-run` | discover and list images without downloading |
| `-v, --verbose` | debug logging |
| `--version` | show version |

Exit codes: `0` all images saved · `1` partial/total failure · `2` bad input.

## Output

```
downloads/
└── mangakakalot.official/
    └── 122180468162651336/
        ├── _manifest.json
        ├── 122180467790651336_01.jpg
        └── ...
```

File extensions come from the response `Content-Type`, not the CDN URL —
Facebook's `.png` paths frequently serve JPEG data.

## How it works

Facebook server-renders only the **first 5** carousel images on the post page;
the rest are lazy-loaded through GraphQL, which is unreachable without a
session. This tool sidesteps that:

1. Resolve the (short) post URL with `curl_cffi` Chrome impersonation.
2. Extract the numeric `story_fbid` from the page's embedded JSON.
3. Fetch `media/set?set=pcb.<story_fbid>` — this page embeds **every** image
   URI at full viewer resolution.
4. Download all URIs in parallel, verbatim (stripping CDN params breaks the
   signed URLs).

Verified on a real 8-image post: 8/8 recovered in a single anonymous run.

## Limitations

- Public posts only; age-gated or region-locked content needs a session.
- Depends on Facebook's embedded JSON layout. If scraping stops working, the
  regexes in `src/fbimages/extract.py` are the place to fix.
- CDN image URLs are signed and expire — the tool always re-discovers them
  fresh; don't save the URIs from `_manifest.json` for later reuse.
- Aggressive batch use may get your IP rate-limited by Facebook.

## Project layout

```
main.py                    entry point (python main.py --help)
src/fbimages/
├── cli.py                 argparse + orchestration
├── models.py              Post / ImageRef dataclasses
├── extract.py             page fetching + story_fbid/image URI parsing
├── downloader.py          asyncio downloads, retries, resume, md5 dedup
└── storage.py             paths, naming, Content-Type map, manifest
tests/                     offline unit tests
urls.txt                   example input
```

## Development

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

## Versioning

Released under [Semantic Versioning](https://semver.org/); history in
[CHANGELOG.md](CHANGELOG.md).

## License

Released under the [MIT License](LICENSE).

## Author

**motebaya**

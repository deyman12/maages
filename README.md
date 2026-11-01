# fbimages-cli

Download **all** images from public Facebook multi-image posts — anonymously,
no login, no cookies. Python 3.10+, single dependency (`curl_cffi`).

## Why this exists

Facebook's post page server-renders only the **first 5** carousel images; the
rest are lazy-loaded through GraphQL, which is not reachable without a
session. This tool works around that by fetching the photo-set page
(`media/set?set=pcb.<story_fbid>`), which embeds every image at full viewer
resolution. Verified on a real 8-image post: 8/8 recovered in one run.

## Installation

```bash
pip install -e .
```

Or run without installing: `python -m fbimages <url>`

## Usage

```bash
python main.py https://web.facebook.com/share/p/1J4E7insiY/
python main.py urls.txt                 # a .txt file works as a positional arg
python main.py -f urls.txt -w 8         # explicit file, 8 parallel downloads
python main.py -n https://facebook.com/<page>/posts/<pfbid...>   # list only
python main.py -v <url>                 # debug logging
python main.py --help
```

Or, after `pip install -e .`: `fbimages <url>`.

## Output

```
downloads/
└── <author>/
    └── <story_fbid>/
        ├── _manifest.json
        ├── <photo_id>_01.jpg
        ├── <photo_id>_02.jpg
        └── ...
```

- `downloads/` lives in the project root (not the current working directory).
- Post folders use the numeric `story_fbid` (e.g. `122180468162651336`).
- Files are named `<photo_id>_<index>.<ext>`; the extension comes from the
  response `Content-Type` because CDN URLs lie (`.png` paths serve JPEG).
- Byte-identical images within a post are deduplicated (md5): the extra copy
  is removed and marked `duplicate_of` in `_manifest.json`.
- `_manifest.json` records source/canonical URLs, dimensions, byte sizes and
  the exact CDN URI per image — useful for auditing or re-fetching.
- Re-running skips already-downloaded images (resume), so partial failures
  self-heal.

## Options

| Flag | Meaning |
|------|---------|
| `-f, --file PATH` | URL list file (repeatable) |
| `-w, --workers N` | parallel image downloads per post (default 4) |
| `-n, --dry-run` | discover images, print, don't download |
| `-v, --verbose` | debug logging |
| `--version` | print version |

## Project layout

```
main.py                entry point: python main.py --help
src/fbimages/
├── __init__.py        version
├── __main__.py        python -m fbimages (after install)
├── cli.py             argparse + orchestration
├── models.py          Post / ImageRef dataclasses
├── extract.py         page fetching, story_fbid + image URI extraction
├── downloader.py      asyncio + curl_cffi AsyncSession, retries, resume, md5 dedup
└── storage.py         paths, naming, Content-Type mapping, manifest
tests/                 unit tests for parsing/naming (no network)
urls.txt               example input
```

## Reliability notes

- All requests use `curl_cffi` Chrome TLS impersonation; three attempts with
  warnings are logged per failure.
- Exit code `0` only when every image of every URL succeeded; `1` on partial
  or total failure; `2` on bad arguments.
- This scrapes Facebook's embedded JSON. If Facebook changes its markup the
  regexes in `extract.py` are the place to fix.

## Versioning

Semantic versioning, tracked in [CHANGELOG.md](CHANGELOG.md).

## Legal note

Intended for publicly available content you have the right to save. Respect
Facebook's Terms of Service and copyright owners.

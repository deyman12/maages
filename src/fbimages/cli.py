import argparse
import logging
import sys
from pathlib import Path

from . import __version__
from .downloader import download_post
from .extract import collect_images, new_session, resolve_post

LOG = logging.getLogger("fbimages")

DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "downloads"


def read_url_file(path: Path) -> list[str]:
    urls = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            urls.append(line)
    return urls


def collect_urls(args) -> list[str]:
    urls = []
    for item in args.urls:
        candidate = Path(item)
        if candidate.is_file():
            LOG.info("Reading URLs from file: %s", candidate)
            urls.extend(read_url_file(candidate))
        else:
            urls.append(item)
    if args.file:
        for path in args.file:
            urls.extend(read_url_file(Path(path)))
    # de-duplicate, keep order
    return list(dict.fromkeys(u for u in urls if u.startswith("http")))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fbimages",
        description="Download all images from public Facebook multi-image "
                    "posts anonymously (no login, no cookies).")
    parser.add_argument("urls", nargs="*",
                        help="Post URLs (accepts /share/p/... short links) "
                             "or .txt files with one URL per line")
    parser.add_argument("-f", "--file", action="append", metavar="PATH",
                        help="Text file with one URL per line (repeatable)")
    parser.add_argument("-w", "--workers", type=int, default=4,
                        help="Parallel image downloads per post (default: 4)")
    parser.add_argument("-n", "--dry-run", action="store_true",
                        help="Discover and list images without downloading")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Debug logging")
    parser.add_argument("--version", action="version",
                        version="%(prog)s " + __version__)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")

    urls = collect_urls(args)
    if not urls:
        LOG.error("No URLs given. Pass post URLs or a urls.txt file.")
        return 2

    root = DEFAULT_OUTPUT
    session = new_session()
    failures = 0
    for url in urls:
        LOG.info("=== Processing %s ===", url)
        try:
            post = collect_images(session, resolve_post(session, url))
            if not post.images:
                LOG.error("No images found for %s", url)
                failures += 1
                continue
            if args.dry_run:
                for img in post.images:
                    LOG.info("[dry-run] %s/%s_%02d  %dx%d  %s", post.slug,
                             img.photo_id, img.index, img.width, img.height,
                             img.uri.split("?")[0])
                continue
            entries, failed = download_post(post, root, args.workers)
            LOG.info("Post %s: %d/%d images in %s", post.slug, len(entries),
                     len(post.images), root / post.slug)
            failures += failed
        except Exception as exc:
            LOG.error("Failed for %s: %s", url, exc)
            failures += 1

    if not args.dry_run:
        LOG.info("All done. %d URL(s), %d failure(s).", len(urls), failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

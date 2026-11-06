import argparse
import logging
import os
import sys
from pathlib import Path

from meta_images import __version__, config
from meta_images.application.services import download_post
from meta_images.infrastructure.extractors.registry import parse_post
from meta_images.infrastructure.http.client import new_session

LOG = logging.getLogger("meta_images")


def resolve_output(explicit=None, env=None, package_root=None) -> Path:
    """Never default inside an installed package directory: precedence is
    --output, MAAGES_OUTPUT_DIR, source-checkout downloads/, cwd/downloads."""
    if explicit:
        return Path(explicit)
    env = os.environ.get("MAAGES_OUTPUT_DIR", "") if env is None else env
    if env:
        return Path(env)
    package_root = package_root or Path(__file__).resolve().parents[4]
    if (package_root / "main.py").exists():  # running from a checkout
        return package_root / "downloads"
    return Path.cwd() / "downloads"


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


def workers_arg(value: str) -> int:
    try:
        n = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if not 1 <= n <= config.MAX_WORKERS:
        raise argparse.ArgumentTypeError(f"must be between 1 and {config.MAX_WORKERS} (got {n})")
    return n


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="meta-images",
        description="Download all images from public Facebook, Threads, "
        "Instagram and Pinterest posts anonymously (no login, "
        "no cookies).",
    )
    parser.add_argument(
        "urls",
        nargs="*",
        help="Post URLs (accepts short share links) or .txt files with one URL per line",
    )
    parser.add_argument(
        "-f",
        "--file",
        action="append",
        metavar="PATH",
        help="Text file with one URL per line (repeatable)",
    )
    parser.add_argument(
        "-s",
        "--source",
        choices=["facebook", "threads", "instagram", "pinterest"],
        help="Force a platform instead of auto-detecting from the URL",
    )
    parser.add_argument(
        "-w",
        "--workers",
        type=workers_arg,
        metavar="N",
        default=4,
        help=f"Parallel image downloads per post, 1-{config.MAX_WORKERS} (default: 4)",
    )
    parser.add_argument(
        "-o",
        "--output",
        metavar="DIR",
        help="Download root directory (default: ./downloads "
        "in a source checkout, cwd/downloads when "
        "installed; overrides MAAGES_OUTPUT_DIR)",
    )
    parser.add_argument(
        "-n", "--dry-run", action="store_true", help="Discover and list images without downloading"
    )
    parser.add_argument(
        "--server",
        action="store_true",
        help="Start the local web UI + API server instead of downloading",
    )
    parser.add_argument(
        "--host", default="127.0.0.1", help="Server bind address for --server (default: 127.0.0.1)"
    )
    parser.add_argument(
        "--port", type=int, default=8765, help="Server port for --server (default: 8765)"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Debug logging")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    return parser


def run_server(host: str, port: int) -> int:
    try:
        import uvicorn
    except ImportError:
        LOG.error("Web server needs uvicorn and fastapi. Install them with:")
        LOG.error('    pip install "meta-images[server]"')
        LOG.error("or, from a checkout:    pip install -r requirements.txt")
        return 2
    from meta_images.interfaces.http.app import create_app

    app = create_app()
    LOG.info("Web UI ready at http://%s:%d/", host, port)
    uvicorn.run(app, host=host, port=port, log_level="warning")
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.server:
        return run_server(args.host, args.port)

    urls = collect_urls(args)
    if not urls:
        LOG.error("No URLs given. Pass post URLs or a urls.txt file.")
        return 2

    root = resolve_output(args.output)
    session = new_session()
    failures = 0
    for url in urls:
        LOG.info("=== Processing %s ===", url)
        try:
            post = parse_post(url, session=session, platform=args.source)
            if not post.images:
                LOG.error("No images found for %s (%s)", url, post.warning or "empty result")
                failures += 1
                continue
            if args.dry_run:
                for img in post.images:
                    LOG.info(
                        "[dry-run] %s/%s_%02d  %dx%d  %s",
                        post.slug,
                        img.image_id,
                        img.index,
                        img.width,
                        img.height,
                        img.uri.split("?")[0],
                    )
                continue
            entries, failed = download_post(post, root, args.workers)
            LOG.info(
                "Post %s: %d/%d images in %s",
                post.slug,
                len(entries),
                len(post.images),
                root / post.slug,
            )
            failures += failed
        except Exception as exc:
            LOG.error("Failed for %s: %s", url, exc)
            failures += 1

    if not args.dry_run:
        LOG.info("All done. %d URL(s), %d failure(s).", len(urls), failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

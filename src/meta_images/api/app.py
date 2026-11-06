"""FastAPI backend for the Maages web UI.

Same-origin API + static SPA hosting: running `python main.py --server`
eliminates CORS entirely, and the GitHub Pages build can talk to this
server when the user runs it locally (permissive CORS on /api only).
"""

import asyncio
import json
import logging
import os
import re
import tempfile
import zipfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from starlette.background import BackgroundTask

from .. import __version__
from ..core import limits, netguard
from ..core.models import REFERER_BY_PLATFORM, Platform
from ..core.registry import parse_post
from ..downloader import collect_zip_items
from ..storage import safe_slug

LOG = logging.getLogger("meta_images.api")

DIST_DIR = Path(__file__).resolve().parents[3] / "web" / "dist"


class UrlsRequest(BaseModel):
    urls: list[str] = Field(min_length=1,
                             max_length=limits.MAX_URLS_PER_REQUEST)
    source: Platform | None = None

    @field_validator("urls")
    @classmethod
    def _urls_are_clean(cls, value):
        cleaned = []
        for item in value:
            item = item.strip()
            if not item or len(item) > 2048 or any(ord(c) < 32 for c in item):
                raise ValueError("each entry must be a printable URL "
                                 "(max 2048 chars)")
            cleaned.append(item)
        return cleaned


CDN_HOSTS = netguard.ALLOWED_CDN_SUFFIXES


def client_error_text(exc: Exception) -> str:
    """Message safe for clients: our own ValueError texts are curated
    validation hints; anything else is collapsed to a generic line."""
    if isinstance(exc, ValueError):
        return str(exc)[:200]
    return "could not process this URL"


def _fetch_bytes(url: str, referer: str):
    # SSRF surface: strict scheme/host/IP/redirect/size validation per hop.
    try:
        return netguard.fetch_image(url, referer)
    except netguard.UrlNotAllowed as exc:
        raise HTTPException(400, str(exc))
    except netguard.FetchError as exc:
        raise HTTPException(502, str(exc))


def _parse_all(urls, source):
    results, failures = [], 0
    for url in urls:
        try:
            results.append(parse_post(url, platform=source).to_dict())
        except Exception as exc:
            LOG.warning("Parse failed for %s: %s", url, exc)
            failures += 1
            results.append({"url": url, "error": client_error_text(exc)})
    return results, failures


def _build_zip(urls, source):
    """Stream the archive to a temp file — an in-memory BytesIO would grow
    with the whole batch and StreamingResponse over it is not memory-safe."""
    fd, path = tempfile.mkstemp(prefix="maages_", suffix=".zip")
    os.close(fd)
    errors = []
    done = []  # (author, post_id, image_count)
    entries = 0
    images_added = 0
    total_bytes = 0
    aborted = None
    try:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as zf:
            for url in dict.fromkeys(urls):  # dup URLs would duplicate entries
                try:
                    post = parse_post(url, platform=source)
                    items = collect_zip_items(post)
                    if not items:
                        errors.append("{}: no images".format(url))
                    for name, content in items:
                        if entries >= limits.MAX_ZIP_ENTRIES:
                            aborted = "archive entry cap ({}) reached".format(
                                limits.MAX_ZIP_ENTRIES)
                            break
                        if images_added >= limits.MAX_IMAGES_PER_BATCH:
                            aborted = "batch image cap ({}) reached".format(
                                limits.MAX_IMAGES_PER_BATCH)
                            break
                        if total_bytes + len(content) > limits.MAX_TOTAL_BYTES:
                            aborted = "total byte cap ({}) reached".format(
                                limits.MAX_TOTAL_BYTES)
                            break
                        zf.writestr(name, content)
                        entries += 1
                        images_added += 1
                        total_bytes += len(content)
                    if aborted:
                        break
                    manifest = {k: v for k, v in post.to_dict().items()
                                if k != "images"}
                    zf.writestr(safe_slug(post) + "/_metadata.json",
                                json.dumps(manifest, indent=2,
                                           ensure_ascii=False))
                    entries += 1
                    done.append((post.author, post.post_id, len(items)))
                except Exception as exc:
                    LOG.warning("Zip failed for %s: %s", url, exc)
                    errors.append("{}: {}".format(url, client_error_text(exc)))
    except Exception:
        _unlink_quietly(path)
        raise
    if aborted:
        LOG.warning("Zip aborted: %s", aborted)
        errors.append(aborted)
    return path, os.path.getsize(path), errors, done


def _unlink_quietly(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def zip_filename(done) -> str:
    def ascii_name(text):
        return re.sub(r"[^\w.-]+", "_", text).strip("._") or "post"

    if len(done) == 1:
        author, post_id, count = done[0]
        return "{}_{}_{}.zip".format(ascii_name(author), ascii_name(post_id),
                                     count)
    posts = len(done)
    images = sum(c for _, _, c in done)
    return "maages_batch_{}posts_{}images.zip".format(posts, images)


def create_app() -> FastAPI:
    app = FastAPI(title="Maages", version=__version__)
    # The static GitHub Pages build may call a locally-running server.
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
        allow_headers=["*"], allow_credentials=False)

    @app.get("/api/health")
    async def health():
        return {"ok": True, "name": "maages", "version": __version__}

    @app.get("/api/image")
    async def image(url: str, platform: Platform = "facebook",
                    name: str | None = None):
        referer = REFERER_BY_PLATFORM.get(platform,
                                          "https://www.facebook.com/")
        content, ctype = await asyncio.to_thread(_fetch_bytes, url, referer)
        ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp",
               "image/gif": "gif"}.get(ctype.split(";")[0].strip(), "jpg")
        base = re.sub(r"[^\w.-]+", "_", (name or "image")).strip("._") or "image"
        base = re.sub(r"\.(jpe?g|png|webp|gif)$", "", base, flags=re.I)
        headers = {"Content-Disposition":
                   'attachment; filename="{}.{}"'.format(base, ext)}
        return Response(content, media_type=ctype, headers=headers)

    @app.post("/api/parse")
    async def parse(req: UrlsRequest):
        results, failures = await asyncio.to_thread(_parse_all, req.urls,
                                                    req.source)
        return {"posts": results, "failures": failures}

    @app.post("/api/zip")
    async def zip_all(req: UrlsRequest):
        path, size, errors, done = await asyncio.to_thread(
            _build_zip, req.urls, req.source)
        # 22 bytes = an empty zip central directory
        if not done or size <= 22:
            _unlink_quietly(path)
            raise HTTPException(422, "; ".join(errors) or "No images found")
        headers = {}
        if errors:
            headers["X-Zip-Errors"] = str(len(errors))
        return FileResponse(path, media_type="application/zip",
                            filename=zip_filename(done), headers=headers,
                            background=BackgroundTask(_unlink_quietly, path))

    if DIST_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(DIST_DIR), html=True),
                  name="spa")
    else:
        @app.get("/")
        async def index():
            return {"name": "maages", "version": __version__,
                    "hint": "Web UI not built. Run: npm --prefix web run build"}

    return app

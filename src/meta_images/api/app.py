"""FastAPI backend for the Maages web UI.

Same-origin API + static SPA hosting: running `python main.py --server`
eliminates CORS entirely, and the GitHub Pages build can talk to this
server when the user runs it locally (permissive CORS on /api only).
"""

import asyncio
import io
import json
import logging
import re
import zipfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import __version__
from ..core.registry import parse_post
from ..downloader import collect_zip_items

LOG = logging.getLogger("meta_images.api")

DIST_DIR = Path(__file__).resolve().parents[3] / "web" / "dist"


class UrlsRequest(BaseModel):
    urls: list[str] = Field(min_length=1, max_length=50)
    source: str | None = None


CDN_HOSTS = ("fbcdn.net", "cdninstagram.com", "instagram.com",
             "scontent")


def _fetch_bytes(url: str, referer: str):
    from urllib.parse import urlparse

    import curl_cffi.requests as cr
    host = urlparse(url).netloc
    if not any(h in host for h in CDN_HOSTS):
        raise HTTPException(400, "Only Meta CDN image hosts may be proxied")
    resp = cr.get(url, impersonate="chrome", timeout=30,
                  headers={"Referer": referer})
    if resp.status_code != 200:
        raise HTTPException(502, "Upstream returned {}".format(resp.status_code))
    return resp.content, resp.headers.get("Content-Type", "image/jpeg")


def _parse_all(urls, source):
    results, failures = [], 0
    for url in urls:
        try:
            results.append(parse_post(url, platform=source).to_dict())
        except Exception as exc:
            LOG.warning("Parse failed for %s: %s", url, exc)
            failures += 1
            results.append({"url": url, "error": str(exc)})
    return results, failures


def _build_zip(urls, source):
    buf = io.BytesIO()
    errors = []
    done = []  # (author, post_id, image_count)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for url in urls:
            try:
                post = parse_post(url, platform=source)
                items = collect_zip_items(post)
                if not items:
                    errors.append("{}: no images".format(url))
                for name, content in items:
                    zf.writestr(name, content)
                manifest = {k: v for k, v in post.to_dict().items()
                            if k != "images"}
                zf.writestr(post.slug + "/_metadata.json",
                            json.dumps(manifest, indent=2, ensure_ascii=False))
                done.append((post.author, post.post_id, len(items)))
            except Exception as exc:
                LOG.warning("Zip failed for %s: %s", url, exc)
                errors.append("{}: {}".format(url, exc))
    buf.seek(0)
    return buf, errors, done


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
    async def image(url: str, platform: str = "facebook",
                    name: str | None = None):
        referer = {"facebook": "https://www.facebook.com/",
                   "threads": "https://www.threads.com/",
                   "instagram": "https://www.instagram.com/"}.get(platform)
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
        buf, errors, done = await asyncio.to_thread(_build_zip, req.urls,
                                                    req.source)
        # 22 bytes = an empty zip central directory
        if not done or buf.getbuffer().nbytes <= 22:
            raise HTTPException(422, "; ".join(errors) or "No images found")
        headers = {"Content-Disposition":
                   'attachment; filename="{}"'.format(zip_filename(done))}
        if errors:
            headers["X-Zip-Errors"] = str(len(errors))
        return StreamingResponse(buf, media_type="application/zip",
                                 headers=headers)

    if DIST_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(DIST_DIR), html=True),
                  name="spa")
    else:
        @app.get("/")
        async def index():
            return {"name": "maages", "version": __version__,
                    "hint": "Web UI not built. Run: npm --prefix web run build"}

    return app

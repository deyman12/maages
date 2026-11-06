"""FastAPI backend for the Maages web UI.

Same-origin API + static SPA hosting: running `python main.py --server`
eliminates CORS entirely, and the GitHub Pages build can talk to this
server when the user runs it locally (permissive CORS on /api only).
"""

import asyncio
import logging
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from starlette.background import BackgroundTask

from .. import __version__
from .. import services
from ..core import limits, netguard
from ..core.models import REFERER_BY_PLATFORM, Platform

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


def _fetch_bytes(url: str, referer: str):
    # SSRF surface: strict scheme/host/IP/redirect/size validation per hop.
    try:
        return netguard.fetch_image(url, referer)
    except netguard.UrlNotAllowed as exc:
        raise HTTPException(400, str(exc))
    except netguard.FetchError as exc:
        raise HTTPException(502, str(exc))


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
        results, failures = await asyncio.to_thread(services.parse_batch,
                                                    req.urls, req.source)
        return {"posts": results, "failures": failures}

    @app.post("/api/zip")
    async def zip_all(req: UrlsRequest):
        archive = await asyncio.to_thread(services.build_archive, req.urls,
                                          req.source)
        # 22 bytes = an empty zip central directory; an archive whose
        # posts all produced zero images is a failure, not a download
        if (not archive.done or archive.size <= 22
                or not sum(c for _a, _p, c in archive.done)):
            services.unlink_quietly(archive.path)
            raise HTTPException(422,
                                "; ".join(archive.errors) or "No images found")
        headers = {}
        if archive.errors:
            headers["X-Zip-Errors"] = str(len(archive.errors))
        return FileResponse(archive.path, media_type="application/zip",
                            filename=zip_filename(archive.done),
                            headers=headers,
                            background=BackgroundTask(services.unlink_quietly,
                                                      archive.path))

    if DIST_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(DIST_DIR), html=True),
                  name="spa")
    else:
        @app.get("/")
        async def index():
            return {"name": "maages", "version": __version__,
                    "hint": "Web UI not built. Run: npm --prefix web run build"}

    return app

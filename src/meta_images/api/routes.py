"""HTTP endpoints: thin shells over the application services (P2.5).

Routes never contain workflow logic — parsing batches and building
archives live in meta_images.services; this module only translates
HTTP in/out (status codes, headers, background cleanup).
"""

import asyncio
import re

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from .. import __version__
from .. import services
from ..core import netguard
from ..core.models import REFERER_BY_PLATFORM, Platform
from .schemas import UrlsRequest

router = APIRouter()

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


@router.get("/api/health")
async def health():
    return {"ok": True, "name": "maages", "version": __version__}


@router.get("/api/image")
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


@router.post("/api/parse")
async def parse(req: UrlsRequest):
    results, failures = await asyncio.to_thread(services.parse_batch,
                                                req.urls, req.source)
    return {"posts": results, "failures": failures}


@router.post("/api/zip")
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

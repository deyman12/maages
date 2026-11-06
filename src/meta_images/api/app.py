"""FastAPI application factory for the Maages web UI (P2.5).

This module owns creation and configuration only; endpoints live in
routes.py and request contracts in schemas.py. Same-origin API + static
SPA hosting: `python main.py --server` eliminates CORS entirely, and the
GitHub Pages build can talk to this server when the user runs it locally
(permissive CORS on /api only).

Deployment configuration (environment variables):
  MAAGES_CORS_ORIGINS  comma-separated allowlist; default "*" so the
                       static Pages build can reach a local server.
                       Set an explicit allowlist in production.
  MAAGES_WEB_DIST      directory of the built SPA (web/dist by default);
                       when absent, "/" serves a JSON hint instead.
"""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .. import __version__
from .routes import router

DEFAULT_DIST_DIR = Path(__file__).resolve().parents[3] / "web" / "dist"


def cors_origins(env=None) -> list[str]:
    env = os.environ if env is None else env
    raw = env.get("MAAGES_CORS_ORIGINS", "*")
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or ["*"]


def dist_dir(env=None) -> Path:
    env = os.environ if env is None else env
    override = env.get("MAAGES_WEB_DIST", "").strip()
    return Path(override) if override else DEFAULT_DIST_DIR


def create_app() -> FastAPI:
    app = FastAPI(title="Maages", version=__version__)
    # The static GitHub Pages build may call a locally-running server.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_methods=["*"],
        allow_headers=["*"],
        allow_credentials=False,
    )
    app.include_router(router)

    dist = dist_dir()
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="spa")
    else:

        @app.get("/")
        async def index():
            return {
                "name": "maages",
                "version": __version__,
                "hint": "Web UI not built. Run: npm --prefix web run build",
            }

    return app

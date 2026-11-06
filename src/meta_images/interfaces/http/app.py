"""FastAPI application factory for the Maages web UI (P2.5).

This module owns creation and configuration only; endpoints live in
routes/ and request contracts in schemas.py. Same-origin API + static
SPA hosting: `python main.py --server` eliminates CORS entirely, and the
GitHub Pages build can talk to this server when the user runs it locally
(permissive CORS on /api only).

Deployment configuration (MAAGES_CORS_ORIGINS, MAAGES_WEB_DIST) is read
in meta_images.config.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from meta_images import __version__, config
from meta_images.interfaces.http.routes import router


def create_app() -> FastAPI:
    app = FastAPI(title="Maages", version=__version__)
    # The static GitHub Pages build may call a locally-running server.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins(),
        allow_methods=["*"],
        allow_headers=["*"],
        allow_credentials=False,
    )
    app.include_router(router)

    dist = config.dist_dir()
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
